import unittest
from unittest.mock import patch

from backend.graph.nodes import router_node
from backend.services.company_interview_context import (
    build_company_context_packet,
    build_round_summary,
    dsa_continuation,
    merge_round_summary,
    ordered_topics,
)
from backend.services.dsa_session_service import DsaSessionService
from backend.services.interview_mode_config import get_mode_config


def _company_question_file():
    return {
        "mode": "company",
        "strict_round_order": True,
        "company": "amazon",
        "company_display_name": "Amazon",
        "role_label": "Software Engineer",
        "topics": [
            {
                "topic": "Round 2 - Technical Depth",
                "round_key": "technical_depth",
                "round_order": 2,
                "round_type": "technical_theory",
                "threshold": 7,
                "primary_question": "Explain a technical tradeoff.",
                "interviewer_prompt": "Dive deep and require concrete evidence.",
            },
            {
                "topic": "Round 1 - Technical / DSA",
                "round_key": "technical_dsa",
                "round_order": 1,
                "round_type": "dsa",
                "dsa_workspace_required": True,
                "threshold": 7,
                "primary_question": "Solve the prepared problem.",
                "interviewer_prompt": "Probe correctness and optimization.",
            },
            {
                "topic": "Round 3 - Leadership Principles / Bar Raiser",
                "round_key": "bar_raiser_lp",
                "round_order": 3,
                "round_type": "behavioral",
                "threshold": 8,
                "primary_question": "Tell me about ownership.",
                "interviewer_prompt": "Require STAR, metrics, and personal ownership.",
            },
        ],
    }


class CompanyModeFlowTests(unittest.TestCase):
    def test_company_rounds_are_always_sorted_by_configured_order(self):
        topics = ordered_topics(_company_question_file())
        self.assertEqual([topic["round_order"] for topic in topics], [1, 2, 3])

    def test_company_dsa_must_continue_to_the_next_configured_round(self):
        action, next_index = dsa_continuation("company", _company_question_file(), 0)
        self.assertEqual(action, "continue_normal")
        self.assertEqual(next_index, 1)

    def test_last_company_round_ends_and_leetcode_mode_never_leaks_into_company_rounds(self):
        action, next_index = dsa_continuation("company", _company_question_file(), 2)
        self.assertEqual((action, next_index), ("end_interview", None))
        self.assertEqual(dsa_continuation("leetcode", _company_question_file(), 0), ("end_interview", None))

    def test_round_summary_is_carried_into_the_next_round_prompt(self):
        question_file = _company_question_file()
        summary = build_round_summary(
            question_file,
            1,
            [
                {
                    "round_key": "technical_depth",
                    "round_order": 2,
                    "score": 8,
                    "reasoning": "Strong tradeoff analysis with a concrete reliability example.",
                }
            ],
        )
        summaries = merge_round_summary([], summary)
        context = build_company_context_packet(question_file, 2, summaries)
        self.assertEqual(summary["average_score"], 8.0)
        self.assertIn("Round 1 - Technical / DSA -> Round 2 - Technical Depth -> Round 3", context)
        self.assertIn("Strong tradeoff analysis", context)
        self.assertIn("Never skip, reorder, merge", context)

    @patch("backend.graph.nodes.call_llm")
    def test_router_advances_only_to_the_next_company_round_and_records_summary(self, mock_llm):
        mock_llm.return_value = '{"response_text":"transition"}'
        question_file = _company_question_file()
        result = router_node(
            {
                "question_file": question_file,
                "mode_config": get_mode_config("company"),
                "current_topic_index": 1,
                "current_topic_turn": 1,
                "current_topic_score": 8,
                "evaluation_notes": [
                    {
                        "round_key": "technical_depth",
                        "round_order": 2,
                        "score": 8,
                        "reasoning": "Good depth and explicit tradeoffs.",
                    }
                ],
                "round_summaries": [],
            }
        )
        self.assertEqual(result["route"], "next_topic")
        self.assertEqual(result["current_topic_index"], 2)
        self.assertEqual(result["round_summaries"][0]["round_key"], "technical_depth")
        self.assertIn("Leadership Principles", result["planner_instruction"])

    @patch("backend.services.dsa_session_service.log_event")
    @patch("backend.services.dsa_session_service.upsert_dsa_attempt")
    @patch("backend.services.dsa_session_service.curated_leetcode_service.select_question")
    @patch("backend.services.dsa_session_service.leetcode_lookup_service.get_company_questions")
    def test_company_bank_is_preferred_over_curated_dsa_bank(
        self,
        company_lookup,
        curated_lookup,
        _upsert,
        _log,
    ):
        company_lookup.return_value = {
            "easy": [],
            "medium": [{"question_id": "company-1", "title": "Company Problem", "difficulty": "medium"}],
            "hard": [],
        }
        service = DsaSessionService()
        selected = service.select_question(session_id=91, company="amazon", difficulty="medium")
        self.assertEqual(selected["question_id"], "company-1")
        curated_lookup.assert_not_called()

    def test_company_mode_requires_shared_dsa_runtime(self):
        config = get_mode_config("company")
        self.assertTrue(config["roundwise"])
        self.assertTrue(config["requires_dsa"])
        self.assertIn("exact configured order", config["system_prompt"])


if __name__ == "__main__":
    unittest.main()
