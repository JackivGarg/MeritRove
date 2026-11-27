"""Publication gates for the internal career-market foundation."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.paths import API_V1_PREFIX
from backend.api.router import api_router
from backend.career.market_models import CareerHiringProgramme, CareerMarketSource
from backend.career.market_routes import (
    ProgrammeReview, SourceReview, create_market_source, create_programme,
    market_operations_dashboard, publish_programme, review_market_source,
)
from backend.career.market_schemas import MarketSourceInput, ProgrammeInput
from backend.career.market_service import applicable_programmes
from backend.career.planner_models import CareerEvidenceItem, CareerPlan, CareerPlanMilestone, CareerPlanProgressEvent
from backend.career.planner_routes import analyse_plan
from backend.career.planner_schemas import CareerPlanRequest
from backend.models import Candidate


class CareerMarketTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        for model in (Candidate, CareerMarketSource, CareerHiringProgramme):
            model.__table__.create(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.admin = Candidate(name="Market Admin", email="market.admin@example.test", password="unused", role="admin")
        self.db.add(self.admin)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_draft_cannot_publish_until_source_review_and_student_scope_is_fresh(self):
        source = create_market_source(MarketSourceInput(
            name="Example employer", source_type="employer", url="https://example.test/careers",
        ), self.db, (self.admin, "admin"))["source"]
        closing = datetime.now(UTC) + timedelta(days=4)
        programme = create_programme(ProgrammeInput(
            source_id=source["id"], employer="Example employer", name="Graduate test",
            edition="2026 round 1", channel="national_programme",
            role_key="backend_developer", graduation_year=2026,
            eligibility_text="Graduating in 2026; verify every rule on the employer page.",
            assessment_text="Online coding test followed by interview.",
            application_url="https://example.test/apply", closes_at=closing,
        ), self.db, (self.admin, "admin"))["programme"]
        self.assertEqual(programme["publication_status"], "draft")
        with self.assertRaises(HTTPException):
            publish_programme(programme["id"], ProgrammeReview(note="Checked the official employer page today."), self.db, (self.admin, "admin"))
        review_market_source(source["id"], SourceReview(status="approved", note="Access and intended use were reviewed for this pilot."), self.db, (self.admin, "admin"))
        publish_programme(programme["id"], ProgrammeReview(note="Confirmed eligibility, assessment and application on the official page."), self.db, (self.admin, "admin"))
        cards = applicable_programmes(
            self.db, role_key="backend_developer", graduation_year=2026,
            employment_type="full_time", hiring_channel="national_programme",
        )
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["eligibility_status"], "needs_confirmation")
        self.assertEqual(applicable_programmes(
            self.db, role_key="backend_developer", graduation_year=2026,
            employment_type="full_time", hiring_channel="campus",
        ), [])
        self.assertEqual(applicable_programmes(
            self.db, role_key="backend_developer", graduation_year=2026,
            employment_type="full_time", hiring_channel="national_programme",
            now=datetime.now(UTC) + timedelta(days=8),
        ), [])

    def test_dashboard_is_admin_only_and_migration_is_private(self):
        with self.assertRaises(HTTPException):
            market_operations_dashboard(self.db, (self.admin, "candidate"))
        self.assertTrue(market_operations_dashboard(self.db, (self.admin, "admin"))["ready"])
        paths = {route.path for route in api_router.routes}
        self.assertIn(f"{API_V1_PREFIX}/career/market/admin/dashboard", paths)
        migration = Path(__file__).resolve().parents[2] / "supabase/migrations/20260927094207_career_market_foundation.sql"
        sql = migration.read_text(encoding="utf-8").lower()
        self.assertIn("alter table public.career_hiring_programmes enable row level security", sql)
        self.assertIn("revoke all on table public.career_hiring_programmes from anon, authenticated", sql)

    def test_published_programme_reaches_student_plan_without_eligibility_claim(self):
        for model in (CareerPlan, CareerEvidenceItem, CareerPlanMilestone, CareerPlanProgressEvent):
            model.__table__.create(self.engine)
        student = Candidate(
            name="Student", email="market.student@example.test", password="unused", role="candidate",
            graduation_year=2026,
        )
        self.db.add(student)
        self.db.commit()
        source = create_market_source(MarketSourceInput(
            name="Employer site", source_type="employer", url="https://jobs.example.test/graduates",
        ), self.db, (self.admin, "admin"))["source"]
        review_market_source(source["id"], SourceReview(
            status="approved", note="Access and intended use reviewed for this source."
        ), self.db, (self.admin, "admin"))
        row = create_programme(ProgrammeInput(
            source_id=source["id"], employer="Example", name="Graduate route", edition="2026",
            channel="national_programme", role_key="backend_developer", graduation_year=2026,
            eligibility_text="The candidate must check degree and marks rules.",
            assessment_text="Coding assessment followed by an interview.",
            application_url="https://jobs.example.test/apply",
            closes_at=datetime.now(UTC) + timedelta(days=5),
        ), self.db, (self.admin, "admin"))["programme"]
        publish_programme(row["id"], ProgrammeReview(note="Checked application, eligibility and stages against the employer site."), self.db, (self.admin, "admin"))
        request = CareerPlanRequest.model_validate({
            "goal_mode": "role_first", "target_role": "Backend Engineer",
            "target_date": "2027-02-01", "weekly_hours": 8,
            "employment_type": "full_time", "hiring_channel": "national_programme",
        })
        with patch("backend.career.planner_routes.cache_service.delete", return_value=False):
            plan = analyse_plan(request, self.db, (student, "candidate"))["plan"]
        self.assertEqual(len(plan["pathways"]), 1)
        self.assertEqual(plan["pathways"][0]["eligibility_status"], "needs_confirmation")


if __name__ == "__main__":
    unittest.main()
