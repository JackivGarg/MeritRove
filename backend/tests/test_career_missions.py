from datetime import UTC, date, datetime, timedelta
from pathlib import Path
import unittest

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.paths import API_V1_PREFIX
from backend.api.router import api_router
from backend.career.mission_catalog import mission_templates_for_track
from backend.career.mission_models import CareerMissionAssignment, CareerMissionPeerReview, CareerMissionSubmission, CareerProofProfile
from backend.career.mission_schemas import MissionPeerReviewRequest, MissionSubmissionRequest
from backend.career.mission_service import add_peer_review, career_proof_card, claim_mission, mission_dashboard, submit_mission
from backend.career.planner_models import CareerPlan, CareerPlanMilestone
from backend.database import Base
from backend.models import Candidate

try:
    from backend.career.leetcode_models import CandidateLeetCodeProfile, LeetCodeProfileSnapshot
except ImportError:
    CandidateLeetCodeProfile = LeetCodeProfileSnapshot = None


class CareerMissionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.student = self._candidate("Mission Student", "mission.student@example.test")
        self.peer = self._candidate("Helpful Peer", "helpful.peer@example.test")
        self._plan(self.student)
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def _candidate(self, name: str, email: str) -> Candidate:
        row = Candidate(
            name=name,
            email=email,
            password="not-used-in-test",
            role="candidate",
            target_roles_json='["Backend Engineer"]',
        )
        self.session.add(row)
        self.session.flush()
        return row

    def _plan(self, candidate: Candidate) -> CareerPlan:
        row = CareerPlan(
            candidate_id=candidate.id,
            goal_mode="role_first",
            target_role_key="backend_developer",
            target_role_label="Junior Backend Developer",
            target_date=date(2027, 6, 1),
            weekly_hours=8,
            input_json="{}",
            result_json="{}",
            is_active=True,
        )
        self.session.add(row)
        self.session.flush()
        return row

    @staticmethod
    def _submission_payload(**changes):
        payload = {
            "repository_url": "https://github.com/example/career-mission",
            "commit_sha": "abcdef0123456789",
            "deployment_url": "https://career-mission.example.app",
            "demo_url": "https://www.youtube.com/watch?v=example123",
            "reflection": "I added validation, health checks, and a small test suite. The error path took the most thought.",
            "declared_files": ["README.md", "app/main.py", "tests/test_health.py", "app/schemas.py", "app/service.py"],
            "is_public": True,
        }
        payload.update(changes)
        return MissionSubmissionRequest.model_validate(payload)

    def _public_peer_submission(self, index: int) -> CareerMissionSubmission:
        now = datetime.now(UTC)
        assignment = CareerMissionAssignment(
            candidate_id=self.peer.id,
            mission_key="backend-api-sprint",
            track="backend_developer",
            title=f"Peer API {index}",
            competency="API design",
            duration_days=3,
            status="completed",
            instructions_json='{"steps":[]}',
            contract_json='{}',
            started_at=now - timedelta(days=2),
            due_at=now + timedelta(days=1),
            submitted_at=now,
        )
        self.session.add(assignment)
        self.session.flush()
        submission = CareerMissionSubmission(
            assignment_id=assignment.id,
            candidate_id=self.peer.id,
            repository_url=f"https://github.com/example/peer-{index}",
            commit_sha="abcdef0123456789",
            deployment_url="https://peer.example.app",
            demo_url="https://www.youtube.com/watch?v=peerexample",
            reflection="A peer project that is present only to test meaningful mission review contribution.",
            declared_files_json='["README.md"]',
            verification_state="evidence_ready",
            verification_json='{"state":"evidence_ready"}',
            is_public=True,
        )
        self.session.add(submission)
        self.session.commit()
        self.session.refresh(submission)
        return submission

    def test_dashboard_keeps_active_assignment_after_role_change(self):
        assignment = claim_mission(self.session, self.student, "backend-api-sprint")
        plan = self.session.query(CareerPlan).filter_by(candidate_id=self.student.id).one()
        plan.target_role_key = "data_analyst"
        plan.target_role_label = "Junior Data Analyst"
        self.session.commit()

        dashboard = mission_dashboard(self.session, self.student)
        self.assertEqual(dashboard["track"], "data_analyst")
        self.assertEqual(dashboard["active_mission"]["id"], assignment["id"])
        active_template = next(item for item in dashboard["mission_catalog"] if item["key"] == "backend-api-sprint")
        self.assertFalse(active_template["claim_locked"])

    def test_claim_submission_and_proof_card_use_a_snapshotted_contract(self):
        dashboard = mission_dashboard(self.session, self.student)
        self.assertEqual(dashboard["track"], "backend_developer")
        self.assertTrue(dashboard["mission_catalog"])

        assignment = claim_mission(self.session, self.student, "backend-api-sprint")
        self.assertEqual(assignment["status"], "in_progress")
        self.assertEqual(assignment["contract"]["required_paths"][0], "README.md")

        completed = submit_mission(self.session, self.student, assignment["id"], self._submission_payload())
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["submission"]["verification_state"], "evidence_ready")
        self.assertEqual(completed["submission"]["verification"]["execution"]["state"], "not_configured")

        card = career_proof_card(self.session, self.student)
        self.assertEqual(card["signals"]["completed_missions"], 1)
        self.assertEqual(card["proofs"][0]["mission_key"], "backend-api-sprint")

    def test_proof_card_shows_active_work_without_counting_it_as_completed_proof(self):
        assignment = claim_mission(self.session, self.student, "backend-api-sprint")

        card = career_proof_card(self.session, self.student)

        self.assertEqual(card["signals"]["completed_missions"], 0)
        self.assertEqual(card["proofs"], [])
        self.assertIsNotNone(card["active_mission"])
        self.assertEqual(card["active_mission"]["id"], assignment["id"])
        self.assertEqual(card["active_mission"]["status"], "in_progress")

    @unittest.skipUnless(CandidateLeetCodeProfile and LeetCodeProfileSnapshot, "optional LeetCode module is not installed")
    def test_proof_card_labels_an_unverified_public_practice_snapshot(self):
        profile = CandidateLeetCodeProfile(
            candidate_id=self.student.id,
            username="public-practice",
            is_verified=False,
        )
        self.session.add(profile)
        self.session.flush()
        self.session.add(LeetCodeProfileSnapshot(
            profile_id=profile.id,
            candidate_id=self.student.id,
            source_fingerprint="public-practice-snapshot",
            profile_score=74.5,
            total_solved=312,
        ))
        self.session.commit()

        card = career_proof_card(self.session, self.student)

        self.assertEqual(card["signals"]["leetcode"]["total_solved"], 312)
        self.assertFalse(card["signals"]["leetcode"]["verified"])

    def test_catalog_has_weekly_and_biweekly_practical_mission_formats(self):
        catalog = mission_dashboard(self.session, self.student)["mission_catalog"]
        self.assertEqual({"weekly", "biweekly"}, {item["cadence"] for item in catalog})
        self.assertTrue(any(item["mission_type"] == "api_build" for item in catalog))
        self.assertTrue(any(item["mission_type"] == "debugging" for item in catalog))
        self.assertTrue(any(item["mission_type"] == "project_clone" for item in catalog))
        self.assertTrue(all(item["duration_days"] in {7, 14} for item in catalog))

    def test_every_supported_track_has_weekly_and_biweekly_briefs(self):
        for track in ("backend_developer", "frontend_developer", "data_analyst", "applied_ml_engineer"):
            catalog = mission_templates_for_track(track)
            self.assertEqual({"weekly", "biweekly"}, {item["cadence"] for item in catalog})
            self.assertTrue(all(item["mission_type_label"] for item in catalog))

    def test_exact_required_paths_cannot_be_claimed_when_missing(self):
        assignment = claim_mission(self.session, self.student, "backend-api-sprint")
        incomplete = submit_mission(
            self.session,
            self.student,
            assignment["id"],
            self._submission_payload(declared_files=["README.md", "app/main.py", "app/service.py", "tests/test_api.py", "app/schemas.py"]),
        )
        self.assertEqual(incomplete["status"], "in_progress")
        self.assertEqual(incomplete["submission"]["verification_state"], "needs_attention")
        failed = [row for row in incomplete["submission"]["verification"]["checks"] if not row["passed"]]
        self.assertIn("required_paths", [row["key"] for row in failed])

    def test_three_qualified_reviews_unlock_the_next_mission(self):
        assignment = claim_mission(self.session, self.student, "backend-api-sprint")
        submit_mission(self.session, self.student, assignment["id"], self._submission_payload())
        with self.assertRaisesRegex(ValueError, "Give 3 more"):
            claim_mission(self.session, self.student, "backend-reliability-sprint")

        for index in range(3):
            peer_submission = self._public_peer_submission(index)
            review = add_peer_review(
                self.session,
                self.student,
                peer_submission.id,
                MissionPeerReviewRequest(signal="helpful", comment=f"Review {index}: the delivered workflow is clear, and I would add a stronger edge-case explanation to the project story."),
            )
            self.assertTrue(review["is_qualified"])

        next_assignment = claim_mission(self.session, self.student, "backend-reliability-sprint")
        self.assertEqual(next_assignment["mission_key"], "backend-reliability-sprint")

    def test_public_gallery_has_reviews_but_never_allows_self_review(self):
        assignment = claim_mission(self.session, self.student, "backend-api-sprint")
        completed = submit_mission(self.session, self.student, assignment["id"], self._submission_payload())
        submission_id = completed["submission"]["id"]
        with self.assertRaisesRegex(ValueError, "own"):
            add_peer_review(self.session, self.student, submission_id, MissionPeerReviewRequest(comment="This is deliberately long enough to qualify, but a candidate cannot review their own completed mission."))
        added = add_peer_review(
            self.session,
            self.peer,
            submission_id,
            MissionPeerReviewRequest(signal="impressive", comment="The validation and clear README make the project easy to inspect. I would next add a concise architecture diagram."),
        )
        self.assertTrue(added["is_qualified"])
        from backend.career.mission_service import mission_gallery

        gallery = mission_gallery(self.session, self.peer, "backend-api-sprint")
        self.assertEqual(gallery["submissions"][0]["review_count"], 1)
        self.assertEqual(gallery["submissions"][0]["reviews"][0]["signal"], "impressive")

    def test_peer_review_requires_delivery_complete_public_evidence(self):
        assignment = claim_mission(self.session, self.student, "backend-api-sprint")
        incomplete = submit_mission(
            self.session,
            self.student,
            assignment["id"],
            self._submission_payload(declared_files=["README.md", "app/main.py", "app/service.py", "tests/test_api.py", "app/schemas.py"]),
        )
        self.assertEqual(incomplete["submission"]["verification_state"], "needs_attention")
        with self.assertRaisesRegex(LookupError, "delivery-complete"):
            add_peer_review(
                self.session,
                self.peer,
                incomplete["submission"]["id"],
                MissionPeerReviewRequest(comment="This feedback is deliberately specific and long enough to qualify, but incomplete public work cannot receive gate credit."),
            )

    def test_submission_urls_reject_private_network_targets(self):
        with self.assertRaises(ValidationError):
            self._submission_payload(deployment_url="https://127.0.0.1/internal")
        with self.assertRaises(ValidationError):
            self._submission_payload(repository_url="https://example.test/owner/repository")

    def test_router_and_migration_keep_mission_records_backend_only(self):
        paths = {route.path for route in api_router.routes}
        self.assertIn(f"{API_V1_PREFIX}/career/missions/dashboard", paths)
        self.assertIn(f"{API_V1_PREFIX}/career/missions/proof-card", paths)
        root = Path(__file__).resolve().parents[2]
        sql = (root / "supabase" / "migrations" / "20260920110000_add_career_missions.sql").read_text(encoding="utf-8").lower()
        self.assertIn("alter table public.career_mission_assignments enable row level security", sql)
        self.assertIn("revoke all on table public.career_mission_submissions from anon, authenticated", sql)
        self.assertIn("timestamp with time zone", sql)


if __name__ == "__main__":
    unittest.main()
