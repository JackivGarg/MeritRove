import json
import unittest
from unittest.mock import patch

from backend.services.delivery_coaching import add_delivery_coaching
from backend.tests import test_runtime_reliability as runtime_fixture
from backend.models import Candidate, CandidateMemory, InterviewEvent, InterviewSession
from backend.services.interview_persistence_service import (
    get_candidate_memory, get_recent_completed_reports, get_session_insights,
)


class DeliveryConsentTests(unittest.TestCase):
    @patch("backend.services.delivery_coaching.call_gemini")
    def test_no_provider_call_without_explicit_consent_and_measurements(self, llm):
        for coaching in ({"enabled": False, "observations": [{"answer_id": "A1"}]},
                         {"enabled": True, "observations": []}):
            self.assertEqual(add_delivery_coaching(coaching, []), coaching)
        llm.assert_not_called()

    @patch("backend.services.delivery_coaching.call_gemini")
    def test_only_supported_answer_references_survive(self, llm):
        llm.return_value = json.dumps({"summary": "Practise framing the decision.", "practice_actions": [
            {"evidence_ref": "[A1]", "action": "State the decision before the detail.", "success_criteria": "Name the decision in the first sentence."},
            {"evidence_ref": "[A9]", "action": "Unsupported", "success_criteria": "Unsupported"}]})
        result = add_delivery_coaching({"enabled": True, "observations": [{"answer_id": "A1", "duration_seconds": 30}]},
                                       [{"role": "user", "answer_id": "A1", "content": "I chose a queue."}])
        self.assertEqual(len(result["practice_actions"]), 1)
        self.assertNotIn("score", result)
        self.assertIn("not an assessment", llm.call_args.args[1])

    @patch("backend.services.delivery_coaching.call_gemini", return_value='{"score":4}')
    def test_unexpected_scoring_payload_cannot_enter_coaching(self, llm):
        original = {"enabled": True, "observations": [{"answer_id": "A1"}]}
        self.assertEqual(add_delivery_coaching(original, []), original)


class InterviewEvidenceOwnershipTests(unittest.TestCase):
    # Reuse the existing isolated SQLite fixture, without inheriting its test cases.
    setUp = runtime_fixture.RuntimeReliabilityTests.setUp
    tearDown = runtime_fixture.RuntimeReliabilityTests.tearDown

    def test_recent_report_history_is_owned_bounded_and_excludes_current(self):
        db = self.Session()
        outsider = Candidate(name="Other", email="other@example.com", password="hash", role="candidate")
        db.add(outsider); db.flush()
        db.add(InterviewSession(candidate_id=outsider.id, status="completed", final_report_json='{"secret":true}'))
        for index in range(7):
            db.add(InterviewSession(candidate_id=self.candidate_id, status="completed", final_report_json=json.dumps({"index": index})))
        db.add(InterviewSession(candidate_id=self.candidate_id, status="active", final_report_json='{"active":true}'))
        db.commit(); db.close()
        with patch("backend.services.interview_persistence_service.SessionLocal", self.Session):
            history = get_recent_completed_reports(self.candidate_id, exclude_session_id=self.session_id)
        self.assertEqual(len(history), 5)
        self.assertEqual([row["report"]["index"] for row in history], [6, 5, 4, 3, 2])

    def test_self_rating_authorization_and_supported_memory(self):
        db = self.Session()
        session = db.get(InterviewSession, self.session_id)
        session.final_report_json = json.dumps({"report_status": "ready", "evidence_profile": [{"topic": "SQL"}],
            "answer_review": [{"question": "Why an index?", "candidate_answer_excerpt": "To avoid a full scan.", "evidence_ref": "[A1]"}]})
        db.add(CandidateMemory(candidate_id=self.candidate_id))
        db.add(InterviewEvent(session_id=self.session_id, event_type="self_reported_confidence", actor="candidate",
                              payload_json='{"confidence_after":4}'))
        db.commit(); db.close()
        with patch("backend.services.interview_persistence_service.SessionLocal", self.Session):
            self.assertIsNone(get_session_insights(self.session_id, self.candidate_id + 100))
            insights = get_session_insights(self.session_id, self.candidate_id)
            memory = get_candidate_memory(self.candidate_id)
        self.assertEqual(insights["session"]["final_report"]["self_reported_confidence"]["after"], 4)
        self.assertEqual(memory["recent_interview_evidence"][0]["answer_evidence"][0]["actual_excerpt"], "To avoid a full scan.")


if __name__ == "__main__":
    unittest.main()
