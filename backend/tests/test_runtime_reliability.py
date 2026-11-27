import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base
from backend.models import Candidate, CandidateMemory, DsaAttempt, InterviewSession, UserBehaviorRaw
from backend.services.behavior_insight_service import summarize_pending_behavior
from backend.services.dsa_flow_utils import candidate_execution_result
from backend.services.interview_mode_config import normalize_interview_type
from backend.services.interview_persistence_service import (
    claim_report_generation,
    get_dsa_submit_count,
    release_report_generation_lease,
    reserve_dsa_submit,
)


class RuntimeReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        db = self.Session()
        candidate = Candidate(name="Candidate", email="candidate@example.com", password="hash", role="candidate")
        db.add(candidate)
        db.flush()
        interview = InterviewSession(candidate_id=candidate.id, interview_type="leetcode", status="completed")
        db.add(interview)
        db.commit()
        self.candidate_id = candidate.id
        self.session_id = interview.id
        db.close()

    def tearDown(self):
        self.engine.dispose()

    def test_report_lease_release_does_not_regress_completed_session(self):
        with patch("backend.services.interview_persistence_service.SessionLocal", self.Session):
            claim = claim_report_generation(self.session_id, self.candidate_id, force=True)
            self.assertEqual(claim["status"], "claimed")
            release_report_generation_lease(self.session_id, self.candidate_id, claim["token"])

        db = self.Session()
        session = db.query(InterviewSession).filter(InterviewSession.id == self.session_id).one()
        self.assertEqual(session.status, "completed")
        self.assertIsNone(session.report_generation_token)
        db.close()

    def test_submit_limit_is_session_wide_and_reserved_atomically(self):
        db = self.Session()
        db.add_all([
            DsaAttempt(session_id=self.session_id, question_title="First", submit_count=3, status="submitted"),
            DsaAttempt(session_id=self.session_id, question_title="Second", submit_count=1, status="active"),
        ])
        db.commit()
        db.close()

        with patch("backend.services.interview_persistence_service.SessionLocal", self.Session):
            self.assertEqual(get_dsa_submit_count(self.session_id), 4)
            reserved = reserve_dsa_submit(self.session_id, limit=5)
            refused = reserve_dsa_submit(self.session_id, limit=5)

        self.assertEqual(reserved, {"reserved": True, "submit_count": 5})
        self.assertFalse(refused["reserved"])
        self.assertEqual(refused["submit_count"], 5)

    def test_failed_behavior_summary_keeps_raw_rows_retryable(self):
        db = self.Session()
        db.add(CandidateMemory(candidate_id=self.candidate_id, behavior_summary="Existing supported history."))
        db.add(UserBehaviorRaw(
            user_id=self.candidate_id,
            candidate_id=self.candidate_id,
            session_id=self.session_id,
            interview_type="normal",
            observation_type="live_buffer_60s",
            raw_text="Candidate compared two implementation tradeoffs.",
        ))
        db.commit()
        db.close()

        with (
            patch("backend.services.behavior_insight_service.SessionLocal", self.Session),
            patch("backend.services.behavior_insight_service.call_behavior_summary_llm", return_value="not-json"),
        ):
            result = summarize_pending_behavior()

        db = self.Session()
        row = db.query(UserBehaviorRaw).one()
        memory = db.query(CandidateMemory).one()
        self.assertEqual(result["failed_users"], 1)
        self.assertIsNone(row.flushed_at)
        self.assertIsNone(row.processing_token)
        self.assertEqual(memory.behavior_summary, "Existing supported history.")
        self.assertIsNone(memory.behavior_processing_token)
        db.close()

    def test_hidden_submit_details_are_not_candidate_visible(self):
        result = candidate_execution_result(
            {
                "status": "wrong_answer",
                "all_passed": False,
                "stdout": "secret harness output",
                "stderr": "generated line contains hidden input [4, 5]",
                "compile_output": "hidden expected value 9",
                "results": [{"name": "Hidden 1", "passed": False, "input": [4, 5], "expected": 9, "actual": 8}],
            },
            submit=True,
        )
        self.assertNotIn("stdout", result)
        self.assertNotIn("stderr", result)
        self.assertNotIn("compile_output", result)
        self.assertNotIn("input", result["results"][0])
        self.assertNotIn("expected", result["results"][0])
        self.assertNotIn("actual", result["results"][0])

    def test_company_context_does_not_override_an_explicit_normal_mode(self):
        self.assertEqual(normalize_interview_type("normal", "Google"), "normal")
        self.assertEqual(normalize_interview_type("company", "Google"), "company")


if __name__ == "__main__":
    unittest.main()
