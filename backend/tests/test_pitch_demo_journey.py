"""Fast isolated checks; never seed or reset the configured hosted database."""
import json
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.models import Candidate, InterviewSession, ResumeReview
from backend.career.planner_models import CareerPlanMilestone
from backend.community.models import Community, CommunityCircle, CommunityPost, CommunityReaction
from backend.readiness.models import PlacementReadinessSnapshot
from backend.scripts import seed_pitch_demo as seed
from backend.scripts.pitch_demo_journey import enrich_pitch_journey


class PitchDemoJourneyTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.cache_patch = patch("backend.scripts.pitch_demo_journey.invalidate_candidate_community_cache")
        self.cache_patch.start()
        for slug in ("ai-ml", "dsa", "placements"):
            self.db.add(Community(slug=slug, name=slug, category="learning"))
        self.db.commit()
        self.candidate = seed._ensure_candidate(self.db, email="pitch@example.test", password="test-only", name="Pitch Demo")
        self.plan = seed._ensure_plan(self.db, self.candidate)
        seed._ensure_practice_evidence(self.db, self.candidate)

    def tearDown(self):
        self.cache_patch.stop()
        self.db.close()
        self.engine.dispose()

    def test_repeatable_journey_preserves_unrelated_activity(self):
        real = InterviewSession(candidate_id=self.candidate.id, session_title="My own rehearsal", status="prepared")
        self.db.add(real)
        self.db.commit()
        result = enrich_pitch_journey(self.db, candidate=self.candidate, plan=self.plan)
        models = (Candidate, InterviewSession, ResumeReview, CommunityCircle, CommunityPost, CommunityReaction, PlacementReadinessSnapshot)
        counts = [self.db.query(model).count() for model in models]
        enrich_pitch_journey(self.db, candidate=self.candidate, plan=self.plan)
        self.assertEqual(counts, [self.db.query(model).count() for model in models])
        self.assertEqual("prepared", self.db.get(InterviewSession, real.id).status)
        self.assertEqual("candidate", self.candidate.role)
        self.assertEqual(seed.LINKEDIN_URL, self.candidate.linkedin_url)
        self.assertEqual(2, result["owned_circles"])
        self.assertEqual(6, result["sample_posts"])
        milestones = self.db.query(CareerPlanMilestone).filter_by(plan_id=self.plan.id).all()
        self.assertEqual({"completed", "in_progress", "not_started"}, {m.status for m in milestones})
        history = [score for score in result["illustrative_readiness_history"] if score is not None]
        self.assertTrue(any(b < a for a, b in zip(history, history[1:])), history)
        for session in self.db.query(InterviewSession).filter(InterviewSession.final_report_json.is_not(None)):
            self.assertTrue(json.loads(session.final_report_json)["is_demo"])

    def test_private_completion_is_explicitly_illustrative_and_does_not_grant_review_credits(self):
        with patch.object(seed, "_latest_public_commit", return_value="a" * 40):
            seed._ensure_completed_mission(self.db, candidate=self.candidate, plan=self.plan,
                mission_key="ml-evaluation-demo", repository_url="https://github.com/example/demo",
                reflection="Illustrative demo reflection, not a real assessment.", completed_days_ago=5)
        enrich_pitch_journey(self.db, candidate=self.candidate, plan=self.plan)
        submission = self.db.query(seed.CareerMissionSubmission).one()
        self.assertFalse(submission.is_public)
        self.assertTrue(json.loads(submission.verification_json)["is_demo"])
        self.assertEqual("not_configured", json.loads(submission.verification_json)["execution"]["state"])
        self.assertEqual(2, len(submission.reviews))
        self.assertTrue(all(not review.is_qualified for review in submission.reviews))


if __name__ == "__main__":
    unittest.main()
