import unittest
from unittest.mock import patch

from backend.graph.graph import build_interview_graph
from backend.graph.nodes import planner_node
from backend.services.dsa_flow_utils import dsa_code_revision
from backend.services.post_interview_report_service import _dsa_evidence


def _dsa_state(candidate_text: str, *, event=None) -> dict:
    return {
        "messages": [{"role": "user", "content": candidate_text}],
        "mode_config": {"interview_type": "leetcode"},
        "question_file": {},
        "dsa_phase": "coding",
        "route": "dsa_live",
        "planner_instruction": "Decide whether to speak, remain silent, or use the DSA tool.",
        "planner_event": event or {"type": "candidate_turn", "candidate_text": candidate_text},
        "dsa_helper_context": {
            "question": {"title": "Two Sum", "content": "Return the two matching indices."},
            "current_code": "class Solution { int[] twoSum(int[] nums, int target) { } }",
            "current_language": "java",
            "code_revision": "revision-1",
        },
    }


class DsaPlannerFlowTests(unittest.TestCase):
    @patch("backend.graph.nodes.call_llm")
    def test_langgraph_preserves_candidate_history_without_reusing_old_speech_on_silence(self, mock_llm):
        mock_llm.return_value = (
            '{"action":"silent","candidate_intent":"coding_update",'
            '"reason":"No intervention is useful.","open_workspace":false,"response_text":""}'
        )
        graph = build_interview_graph()
        result = graph.invoke(
            _dsa_state("I am still coding."),
            {"configurable": {"thread_id": "test-dsa-silent"}},
        )

        self.assertEqual(result["planner_action"], "silent")
        self.assertEqual(result["planner_response"], "")
        self.assertEqual(result["messages"], [{"role": "user", "content": "I am still coding."}])

    @patch("backend.graph.nodes.call_llm")
    def test_candidate_progress_can_result_in_true_silence(self, mock_llm):
        mock_llm.return_value = (
            '{"action":"silent","candidate_intent":"coding_update",'
            '"reason":"Candidate is working and did not request input.","tool_focus":"","response_text":""}'
        )

        result = planner_node(_dsa_state("I am implementing it now."))

        self.assertEqual(result["planner_action"], "silent")
        self.assertEqual(result["planner_response"], "")
        self.assertNotIn("messages", result)
        decision_prompt = mock_llm.call_args.args[0]
        self.assertIn("Coding workspace has code: True", decision_prompt)
        self.assertIn("Choose silent", decision_prompt)

    @patch("backend.graph.nodes.local_dsa_helper_service.planner_query")
    @patch("backend.graph.nodes.call_llm")
    def test_hint_request_is_planner_first_then_uses_dsa_tool(self, mock_llm, mock_tool):
        mock_llm.side_effect = [
            (
                '{"action":"call_dsa_tool","candidate_intent":"hint_request",'
                '"reason":"Technical guidance is requested.",'
                '"tool_focus":"Find the mildest useful hint for the current code.","response_text":""}'
            ),
            '{"action":"speak","reason":"A narrow hint is useful.","response_text":"What information must stay associated with each stored value?"}',
        ]
        mock_tool.return_value = {
            "has_signal": True,
            "issue": "The structure does not retain indices.",
            "safe_to_show": "Consider what information must stay associated with each stored value.",
            "confidence": 0.95,
        }

        result = planner_node(_dsa_state("Can I get a hint?"))

        self.assertEqual(result["planner_action"], "speak")
        self.assertIn("associated", result["planner_response"])
        self.assertTrue(result["planner_decision"]["tool_used"])
        mock_tool.assert_called_once()
        self.assertEqual(mock_tool.call_args.kwargs["task"], "planner_on_demand")
        self.assertIn("class Solution", mock_tool.call_args.kwargs["code"])

    @patch("backend.graph.nodes.local_dsa_helper_service.planner_query")
    @patch("backend.graph.nodes.call_llm")
    def test_execution_analysis_is_not_reanalyzed_by_on_demand_tool(self, mock_llm, mock_tool):
        mock_llm.return_value = (
            '{"action":"speak","candidate_intent":"execution_result",'
            '"reason":"A precise debugging direction is available.","tool_focus":"",'
            '"response_text":"Check the collection type used in your declaration before running again."}'
        )
        state = _dsa_state(
            "",
            event={
                "type": "execution_feedback",
                "code_revision": "revision-1",
                "analysis": {"error_category": "compile", "relevant_location": "declaration"},
            },
        )

        result = planner_node(state)

        self.assertEqual(result["planner_action"], "speak")
        mock_tool.assert_not_called()

    @patch("backend.graph.nodes.local_dsa_helper_service.planner_query")
    @patch("backend.graph.nodes.call_llm")
    def test_planner_can_open_workspace_after_tool_review_without_more_questions(self, mock_llm, mock_tool):
        mock_llm.side_effect = [
            (
                '{"action":"call_dsa_tool","candidate_intent":"initial_approach",'
                '"reason":"Check whether the approach is sufficient to begin.",'
                '"tool_focus":"Assess the initial approach.","open_workspace":false,"response_text":""}'
            ),
            (
                '{"action":"silent","reason":"The candidate can begin coding.",'
                '"open_workspace":true,"response_text":""}'
            ),
        ]
        mock_tool.return_value = {
            "has_signal": True,
            "issue": "The initial direction is viable.",
            "safe_to_show": "",
            "confidence": 0.9,
        }

        state = _dsa_state("I will scan once and store each value with its index.")
        state["dsa_phase"] = "pre_coding"
        result = planner_node(state)

        self.assertEqual(result["planner_action"], "silent")
        self.assertTrue(result["planner_decision"]["open_workspace"])

    @patch("backend.graph.nodes.local_dsa_helper_service.planner_query")
    @patch("backend.graph.nodes.call_llm")
    def test_external_intervention_uses_existing_analysis_when_response_field_is_missing(self, mock_llm, mock_tool):
        mock_llm.return_value = (
            '{"action":"speak","candidate_intent":"observer_intervention",'
            '"reason":"The current issue is material.","tool_focus":"","response_text":""}'
        )
        state = _dsa_state(
            "",
            event={
                "type": "observer_intervention",
                "code_revision": "revision-1",
                "analysis": {"safe_hint": "Check whether your stored data can recover the required indices."},
            },
        )

        result = planner_node(state)

        self.assertEqual(result["planner_action"], "speak")
        self.assertIn("required indices", result["planner_response"])
        mock_tool.assert_not_called()

    def test_code_revisions_change_only_when_workspace_content_changes(self):
        first = dsa_code_revision("code", "notes", "python")
        self.assertEqual(first, dsa_code_revision("code", "notes", "python"))
        self.assertNotEqual(first, dsa_code_revision("code changed", "notes", "python"))

    def test_report_evidence_keeps_execution_history_and_planner_decisions(self):
        context = {
            "dsa_attempts": [{"question_title": "Two Sum", "code_snapshot": "final code"}],
            "events": [
                {
                    "event_type": "run_code",
                    "created_at": "2026-07-15T00:00:00",
                    "payload": {"language": "java", "result": {"status": "compilation_error", "all_passed": False}},
                },
                {
                    "event_type": "submit_code",
                    "created_at": "2026-07-15T00:01:00",
                    "payload": {"language": "java", "result": {"status": "passed", "all_passed": True}},
                },
                {
                    "event_type": "dsa_planner_decision",
                    "created_at": "2026-07-15T00:00:30",
                    "payload": {"trigger": "observer_intervention", "action": "silent"},
                },
            ],
        }

        evidence = _dsa_evidence(context)

        self.assertEqual(len(evidence["execution_history"]), 2)
        self.assertTrue(evidence["execution_history"][-1]["all_passed"])
        self.assertEqual(evidence["planner_interventions"][0]["action"], "silent")


if __name__ == "__main__":
    unittest.main()
