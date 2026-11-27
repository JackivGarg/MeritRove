"""Synthetic source-panel tests; no employer API is called by this suite."""

from datetime import UTC, datetime
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.career.market_claim_service import approved_claims, pay_claim_preview, publish_claim, skill_claim_preview, wilson_lower
from backend.career.market_intelligence_models import (
    CareerMarketClaim, CareerMarketCollectionRun, CareerMarketExtractionAudit,
    CareerMarketPayObservation, CareerMarketPosting, CareerMarketPostingChange,
    CareerMarketSkillMention,
)
from backend.career.market_intelligence_routes import (
    CollectorConfig, ObservationReview, RightsReview, configure_collector,
    observatory_dashboard, review_collection_rights, review_skill,
)
from backend.career.market_models import CareerHiringProgramme, CareerMarketSource
from backend.career.market_observatory_service import (
    MarketCollectionError, collect_source, normalize_board, persist_snapshot,
)
from backend.models import Candidate


class CareerMarketObservatoryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        for model in (Candidate, CareerMarketSource, CareerHiringProgramme, CareerMarketCollectionRun, CareerMarketPosting,
                      CareerMarketPostingChange, CareerMarketSkillMention, CareerMarketPayObservation,
                      CareerMarketExtractionAudit, CareerMarketClaim):
            model.__table__.create(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.admin = Candidate(name="Market Reviewer", email="reviewer-market@example.test", password="unused", role="admin")
        self.source = CareerMarketSource(
            name="Example board", source_type="ats", url="https://boards.greenhouse.io/example",
            access_status="approved", collection_adapter="greenhouse", collection_token="example",
            collection_rights_status="approved", collection_rights_note="Approved for this synthetic test",
            collection_rights_reviewed_at=datetime.now(UTC),
        )
        self.db.add_all([self.admin, self.source])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    @staticmethod
    def board(second=True, changed=False):
        jobs = [{
            "id": 123, "title": "Junior Backend Engineer", "location": {"name": "Bengaluru, India"},
            "absolute_url": "https://boards.greenhouse.io/example/jobs/123",
            "content": "<p>Python, FastAPI, PostgreSQL and pytest. Full-time.</p>" if not changed else "<p>Python, SQL and tests. Full-time.</p>",
        }]
        if second:
            jobs.append({
                "id": 124, "title": "Senior Backend Engineer", "location": {"name": "Remote"},
                "absolute_url": "https://boards.greenhouse.io/example/jobs/124", "content": "<p>Python</p>",
            })
        return {"jobs": jobs}

    def test_normalization_does_not_promote_senior_or_raw_description(self):
        jobs = normalize_board("greenhouse", "Example board", self.board())
        self.assertEqual(jobs[0].role_key, "backend_developer")
        self.assertEqual(jobs[0].country_code, "IN")
        self.assertEqual(jobs[0].experience_band, "entry")
        self.assertEqual(jobs[0].employment_type, "full_time")
        self.assertIn(("fastapi", "fastapi"), jobs[0].skills)
        self.assertIsNone(jobs[1].role_key)
        self.assertFalse(hasattr(jobs[0], "description"))

    def test_indiana_is_not_misclassified_as_india(self):
        board = self.board(second=False)
        board["jobs"][0]["location"] = {"name": "Indianapolis, Indiana"}
        self.assertIsNone(normalize_board("greenhouse", "Example board", board)[0].country_code)

    def test_snapshot_intervals_changes_and_quality_gates(self):
        initial = normalize_board("greenhouse", "Example board", self.board())
        first = persist_snapshot(self.db, self.source.id, "2026-09-29", initial)
        self.assertEqual((first.created_count, first.changed_count, first.closed_count), (2, 0, 0))
        self.assertEqual(persist_snapshot(self.db, self.source.id, "2026-09-29", initial).id, first.id)
        second = persist_snapshot(self.db, self.source.id, "2026-09-30", initial)
        self.assertEqual((second.created_count, second.changed_count, second.closed_count), (0, 0, 0))
        next_jobs = normalize_board("greenhouse", "Example board", self.board(second=False, changed=True))
        third = persist_snapshot(self.db, self.source.id, "2026-10-01", next_jobs)
        self.assertEqual((third.created_count, third.changed_count, third.closed_count), (0, 1, 1))
        self.assertEqual(self.db.query(CareerMarketPostingChange).count(), 4)
        self.assertEqual(self.db.query(CareerMarketPosting).filter(CareerMarketPosting.closed_at.is_(None)).count(), 1)
        claim = skill_claim_preview(self.db, role_key="backend_developer", skill_key="python")
        self.assertFalse(claim["publishable"])
        self.assertFalse(claim["gates"]["source_panel"])
        self.assertEqual(claim["posting_count"], 1)
        self.assertEqual(pay_claim_preview(self.db, role_key="backend_developer")["numerator"], 0)
        self.assertEqual(observatory_dashboard(self.db, (self.admin, "admin"))["posting_count"], 1)

    def test_odd_panel_drop_fails_without_closing_jobs(self):
        board = self.board(second=False)
        for job_id in (125, 126):
            board["jobs"].append({"id": job_id, "title": "Junior Backend Engineer",
                                  "location": {"name": "India"},
                                  "absolute_url": f"https://boards.greenhouse.io/example/jobs/{job_id}",
                                  "content": "Python. Full-time."})
        persist_snapshot(self.db, self.source.id, "full", normalize_board("greenhouse", "Example board", board))
        with self.assertRaisesRegex(MarketCollectionError, "more than half"):
            persist_snapshot(self.db, self.source.id, "partial", normalize_board("greenhouse", "Example board", self.board(second=False)))
        self.assertEqual(self.db.query(CareerMarketPosting).filter(CareerMarketPosting.closed_at.is_(None)).count(), 3)

    def test_source_rights_and_collection_switch(self):
        with patch.dict("os.environ", {"CAREER_MARKET_COLLECTION_ENABLED": "false"}):
            with self.assertRaisesRegex(MarketCollectionError, "disabled"):
                collect_source(self.db, self.source.id, "today")
        configure_collector(self.source.id, CollectorConfig(adapter="lever", board_token="example"), self.db, (self.admin, "admin"))
        self.assertEqual(self.source.collection_rights_status, "pending")
        with self.assertRaisesRegex(MarketCollectionError, "rights"):
            persist_snapshot(self.db, self.source.id, "today", [])
        review_collection_rights(self.source.id, RightsReview(
            status="approved", reference_url="https://example.test/terms",
            note="The source owner approved this use of their public postings after a documented rights review.",
        ), self.db, (self.admin, "admin"))
        self.assertEqual(self.source.collection_rights_status, "approved")

    def test_skill_review_requires_active_source_and_human_note(self):
        job = normalize_board("greenhouse", "Example board", self.board(second=False))
        persist_snapshot(self.db, self.source.id, "first", job)
        mention = self.db.query(CareerMarketSkillMention).filter_by(skill_key="python").one()
        review_skill(mention.id, ObservationReview(status="approved", note="I compared this mention with the source posting and confirmed it is relevant."), self.db, (self.admin, "admin"))
        self.assertEqual(mention.review_status, "approved")
        self.source.collection_rights_status = "rejected"
        self.db.commit()
        preview = skill_claim_preview(self.db, role_key="backend_developer", skill_key="python")
        self.assertEqual(preview["posting_count"], 0)

    def test_wilson_bound_is_conservative(self):
        self.assertEqual(wilson_lower(0, 0), 0)
        self.assertLess(wilson_lower(90, 100), 0.90)

    def test_lever_and_ashby_pay_remains_unreviewed(self):
        lever = normalize_board("lever", "Lever employer", [{
            "id": "abc", "text": "Junior Backend Developer", "categories": {"location": "Mumbai", "commitment": "Full-time"},
            "country": "IN", "hostedUrl": "https://jobs.lever.co/example/abc",
            "descriptionPlain": "Python and SQL", "salaryRange": {"min": 600000, "max": 900000, "currency": "INR", "interval": "per-year"},
        }])
        self.assertEqual(lever[0].pay[3:], ("annual", "unspecified"))
        ashby = normalize_board("ashby", "Ashby employer", {"jobs": [{
            "jobUrl": "https://jobs.ashbyhq.com/example/abc", "title": "Junior Backend Engineer",
            "location": "Pune, India", "employmentType": "FullTime", "descriptionPlain": "FastAPI and pytest",
            "compensation": {"compensationTiers": [{"components": [{"compensationType": "Salary", "minValue": 500000,
                "maxValue": 700000, "currencyCode": "INR", "interval": "1 YEAR"}]}]},
        }]})
        self.assertEqual(ashby[0].pay[3:], ("annual", "unspecified"))

    def test_claim_needs_diverse_fresh_panel_and_labelled_audit(self):
        now = datetime.now(UTC)
        sources = [self.source]
        for index in range(2, 11):
            source = CareerMarketSource(name=f"Employer {index}", source_type="ats",
                                        url=f"https://boards.greenhouse.io/employer{index}",
                                        access_status="approved", collection_adapter="greenhouse",
                                        collection_token=f"employer{index}", collection_rights_status="approved",
                                        collection_rights_note="Reviewed test fixture rights", collection_rights_reviewed_at=now)
            self.db.add(source)
            sources.append(source)
        self.db.flush()
        for source in sources:
            self.db.add(CareerMarketCollectionRun(source_id=source.id, run_key="fixture", adapter="greenhouse",
                                                  status="succeeded", completed_at=now, discovered_count=5))
            for index in range(5):
                posting = CareerMarketPosting(
                    source_id=source.id, external_id=f"job-{index}", employer=source.name,
                    title="Junior Backend Engineer", role_key="backend_developer", location_text="India",
                    country_code="IN", experience_band="entry", employment_type="full_time",
                    official_url=f"https://boards.greenhouse.io/{source.collection_token}/jobs/{index}",
                    fingerprint="a" * 64, description_hash="b" * 64, description_present=True,
                    first_seen_at=now, last_seen_at=now,
                )
                self.db.add(posting)
                self.db.flush()
                self.db.add(CareerMarketSkillMention(posting_id=posting.id, skill_key="python", matched_alias="python",
                                                     extraction_version="aliases-v1", review_status="approved",
                                                     reviewer_id=self.admin.id, reviewed_at=now,
                                                     review_note="Confirmed against the official job page."))
                if index < 3:
                    self.db.add(CareerMarketPayObservation(posting_id=posting.id, minimum=600000, maximum=900000,
                                                           currency="INR", period="annual", basis="base",
                                                           review_status="approved", reviewer_id=self.admin.id,
                                                           reviewed_at=now, review_note="Verified annual base pay."))
        self.db.commit()
        before_audit = skill_claim_preview(self.db, role_key="backend_developer", skill_key="python", now=now)
        self.assertFalse(before_audit["publishable"])
        self.assertFalse(before_audit["gates"]["labelled_sample"])
        self.db.add(CareerMarketExtractionAudit(role_key="backend_developer", skill_key="python",
                                                extraction_version="aliases-v1", true_positive=200, false_positive=5,
                                                false_negative=5, reviewer_id=self.admin.id,
                                                note="Independently sampled postings and negatives for the synthetic fixture."))
        self.db.commit()
        skill = skill_claim_preview(self.db, role_key="backend_developer", skill_key="python", now=now)
        self.assertTrue(skill["publishable"])
        published = publish_claim(self.db, self.admin.id, skill)
        self.assertEqual(published.posting_count, 50)
        self.assertEqual(len(approved_claims(self.db, role_key="backend_developer", country_code="IN", employment_type="full_time")), 1)
        pending = self.db.query(CareerMarketSkillMention).limit(3).all()
        for mention in pending:
            mention.review_status = "pending"
        self.db.commit()
        self.assertFalse(skill_claim_preview(self.db, role_key="backend_developer", skill_key="python")["gates"]["mention_review_coverage"])
        self.assertEqual(approved_claims(self.db, role_key="backend_developer", country_code="IN", employment_type="full_time"), [])
        for mention in pending:
            mention.review_status = "approved"
        self.db.commit()
        pay = pay_claim_preview(self.db, role_key="backend_developer", now=now)
        self.assertTrue(pay["publishable"])
        self.assertEqual(pay["numerator"], 30)
        self.source.collection_rights_status = "rejected"
        self.db.commit()
        self.assertEqual(approved_claims(self.db, role_key="backend_developer", country_code="IN", employment_type="full_time"), [])


if __name__ == "__main__":
    unittest.main()
