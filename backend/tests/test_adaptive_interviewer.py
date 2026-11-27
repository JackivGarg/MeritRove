import json
import unittest
from unittest.mock import patch

from backend.graph.adaptive_interviewer import (
    adaptive_interviewer_node, DecisionTextStream, InterviewDecision,
    validate_policy, topic_ledger, plan_dsa_handoff, response_sink,
)
from backend.graph.graph import build_interview_graph
from backend.services.evaluation_service import EvaluationService
from backend.services.post_interview_report_service import _event_transcript, _session_context_sections
from backend.services.interview_progress import evidence_profile, compare_progress, RUBRIC_VERSION
from backend.services.long_answer_review import review_long_answer


def state(mode="normal"):
    return {"messages": [{"role": "model", "content": "Explain your design."},
        {"role": "user", "content": "I compared indexing strategies and measured latency.", "answer_id": "A1"}],
        "question_file": {"mode": mode, "topics": [{"topic": "SQL", "difficulty": "medium"},
            {"topic": "APIs", "difficulty": "medium"}, {"topic": "DSA", "round_type": "dsa"}]},
        "mode_config": {"interview_type": mode}, "current_topic_index": 0,
        "current_topic_turn": 9, "topic_coverage": {"0": {"status": "asked"}},
        "evaluation_notes": [], "verbal_elapsed_seconds": 380}


def decision(action="probe", target=0, assessment="assessed", score=8):
    return {"action": action, "target_topic_index": target,
        "evidence": {"assessment": assessment, "quote": "measured latency", "score": score,
                     "reasoning": "Measured a concrete outcome", "difficulty": "medium"},
        "summary": "Candidate compared indexing strategies.",
        "response_text": "What tradeoff did that introduce?"}


class AdaptiveInterviewTests(unittest.TestCase):
    def test_normal_profile_cannot_route_to_coding(self):
        s = state()
        with self.assertRaises(ValueError):
            validate_policy(InterviewDecision.model_validate(decision("switch_dsa", 2)),
                            s, topic_ledger(s), s["messages"][-1]["content"])

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_prepared_opening_needs_no_live_model_call(self, llm):
        s = state()
        s["messages"] = []
        opening = decision(assessment="uncertain")
        opening["evidence"] = None
        s["question_file"]["prepared_opening"] = opening
        result = adaptive_interviewer_node(s)
        llm.assert_not_called()
        self.assertEqual(result["planner_response"], opening["response_text"])
        self.assertEqual(result["evaluation_notes"], [])

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_validated_streamed_handoff_survives_malformed_private_tail(self, llm):
        raw = ('{"action":"next_topic","target_topic_index":1,"answer_assessment":"assessed",'
               '"answer_quote":"measured latency","response_text":"How do you design a retry?","evidence":broken}')
        def stream(*args, **kwargs):
            kwargs["on_delta"](raw)
            return raw
        llm.side_effect = stream
        spoken = []
        token = response_sink.set(spoken.append)
        try:
            result = adaptive_interviewer_node(state())
        finally:
            response_sink.reset(token)
        self.assertEqual("".join(spoken), result["planner_response"])
        self.assertEqual(result["current_topic_index"], 1)
        self.assertIsNone(result["current_topic_score"])

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_single_call_not_three_turn_limit_or_score_threshold(self, llm):
        llm.return_value = json.dumps(decision())
        result = adaptive_interviewer_node(state())
        llm.assert_called_once()
        self.assertEqual(result["current_topic_index"], 0)
        self.assertEqual(result["current_topic_turn"], 10)
        self.assertEqual(result["evaluation_notes"][0]["evidence_ref"], "[A1]")

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_low_score_can_move_without_forced_followup(self, llm):
        llm.return_value = json.dumps(decision("next_topic", 1, score=2))
        result = adaptive_interviewer_node(state())
        self.assertEqual(result["current_topic_index"], 1)
        self.assertEqual(result["topic_coverage"]["0"]["status"], "answered")
        self.assertEqual(result["topic_coverage"]["1"]["status"], "asked")

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_no_invented_score_or_coverage_on_bad_json(self, llm):
        llm.return_value = "bad json"
        result = adaptive_interviewer_node(state())
        self.assertIsNone(result["current_topic_score"])
        self.assertEqual(result["topic_coverage"]["0"]["status"], "asked")
        self.assertFalse(result["is_complete"])

    def test_no_early_end_or_company_skip(self):
        s = state("company")
        for data in (decision("end"), decision("switch_dsa", 2)):
            with self.assertRaises(ValueError):
                validate_policy(InterviewDecision.model_validate(data), s, topic_ledger(s), s["messages"][-1]["content"])

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_hybrid_ai_can_switch_before_last_verbal_topic(self, llm):
        llm.return_value = json.dumps(decision("switch_dsa", 2))
        result = adaptive_interviewer_node(state("hybrid"))
        self.assertEqual(result["current_topic_index"], 2)
        self.assertEqual(result["topic_coverage"]["1"]["status"], "unasked")

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_handoff_returns_to_uncovered_topic_before_dsa_index(self, llm):
        s = state("hybrid")
        s["current_topic_index"] = 2
        s["topic_coverage"] = {"0": {"status": "answered"}, "1": {"status": "unasked"}, "2": {"status": "asked"}}
        data = decision("next_topic", 1)
        data["evidence"] = None
        llm.return_value = json.dumps(data)
        result = plan_dsa_handoff(s)
        self.assertEqual(result["current_topic_index"], 1)
        self.assertEqual(result["topic_coverage"]["2"]["status"], "answered")
        self.assertEqual(len(result["messages"]), 3)
        self.assertEqual(result["evaluation_notes"], [])

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_full_answer_and_supported_memory_reach_planner(self, llm):
        s = state()
        answer = "Earlier evidence. " * 90 + "I compared indexing strategies and measured latency."
        s["messages"][-1]["content"] = answer
        s["candidate_memory"] = {"improvement_areas": ["Discuss query tradeoffs"]}
        llm.return_value = json.dumps(decision())
        adaptive_interviewer_node(s)
        sent = json.loads(llm.call_args.args[0])
        self.assertEqual(sent["latest_answer"], answer)
        self.assertIn("Discuss query tradeoffs", str(sent))

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_stretch_never_becomes_selected_level_penalty(self, llm):
        data = decision(score=1)
        data["evidence"]["difficulty"] = "stretch"
        llm.return_value = json.dumps(data)
        self.assertIsNone(adaptive_interviewer_node(state())["current_topic_score"])

    def test_incremental_text_never_leaks_private_json_or_unicode_escapes(self):
        chunks = []
        data = decision()
        data["response_text"] = 'Could you explain "why"? 😀'
        parser = DecisionTextStream(lambda d: InterviewDecision.model_validate(d), chunks.append)
        for char in json.dumps(data, ensure_ascii=True):
            parser.feed(char)
        self.assertEqual("".join(chunks), data["response_text"])
        self.assertNotIn("reasoning", "".join(chunks))

    def test_stream_prefix_rejected_before_candidate_text(self):
        s = state("company")
        chunks = []
        parser = DecisionTextStream(lambda d: validate_policy(InterviewDecision.model_validate(d), s, topic_ledger(s), s["messages"][-1]["content"]), chunks.append)
        with self.assertRaises(ValueError):
            parser.feed(json.dumps(decision("switch_dsa", 2)))
        self.assertEqual(chunks, [])

    @patch("backend.graph.adaptive_interviewer.call_llm_stream")
    def test_graph_history_not_duplicated_and_stream_sink_propagates(self, llm):
        def reply(*args, **kwargs):
            raw = json.dumps(decision())
            kwargs["on_delta"](raw)
            return raw
        llm.side_effect = reply
        chunks = []
        token = response_sink.set(chunks.append)
        try:
            graph = build_interview_graph()
            result = graph.invoke(state(), {"configurable": {"thread_id": "adaptive-test"}})
            self.assertEqual(len(result["messages"]), 3)
            result = graph.invoke({"messages": [{"role": "user", "content": "Again I measured latency.", "answer_id": "A2"}]}, {"configurable": {"thread_id": "adaptive-test"}})
            self.assertEqual(len(result["messages"]), 5)
            self.assertEqual(len(result["evaluation_notes"]), 2)
            self.assertEqual("".join(chunks), decision()["response_text"] * 2)
        finally:
            response_sink.reset(token)

    def test_amended_answer_keeps_original_evidence_id(self):
        history = _event_transcript({"events": [
            {"event_type": "user_text", "payload": {"text": "First part", "answer_id": "A1"}},
            {"event_type": "user_text", "payload": {"text": "Second part", "answer_id": "A1", "amended_answer_text": "First part plus second part"}},
        ]})
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["answer_id"], "A1")
        self.assertEqual(history[0]["content"], "First part plus second part")

    def test_report_rejects_fake_references_and_quotes(self):
        report = EvaluationService()._normalize_report({"technical_score": 9, "verdict": "Needs Practice",
            "metric_evidence": {"technical": {"evidence": ["Great architecture [A99]"]}},
            "answer_review": [{"question": "Why?", "evidence_ref": "[A1]", "candidate_answer_excerpt": "Invented project"}]},
            {"answer_evidence": {"A1": "I measured latency"}})
        self.assertIsNone(report["technical_score"])
        self.assertEqual(report["answer_review"], [])

    @patch("backend.services.evaluation_service.call_gemini")
    def test_delivery_data_never_reaches_scoring_model(self, llm):
        llm.return_value = json.dumps({"technical_score": 7, "summary": "Measured latency [A1]", "verdict": "Needs Practice",
            "metric_evidence": {"technical": {"evidence": ["Measured latency [A1]"]}}})
        history = [{"role": "user", "content": "I measured latency with a load generator and compared indexing strategies."}] * 3
        EvaluationService().evaluate_interview(history, {}, {}, context_sections={
            "interview_preferences": {"delivery_coaching": True}, "delivery_observations": [{"secret_delivery_marker": 123}],
            "self_reported_confidence": {"secret_rating_marker": 2}})
        self.assertNotIn("secret_delivery_marker", llm.call_args.args[0])
        self.assertNotIn("secret_rating_marker", llm.call_args.args[0])
        self.assertTrue(llm.call_args.kwargs["preserve_evidence"])

    def test_coaching_disabled_by_default(self):
        sections = _session_context_sections({"session": {}, "events": []})
        self.assertEqual(sections["delivery_observations"], [])

    def test_progress_requires_like_for_like_and_two_grounded_samples(self):
        row = {"topic": "SQL", "difficulty": "medium", "assistance": "none", "score": 7,
               "evidence_ref": "[A1]", "rubric_version": RUBRIC_VERSION}
        prior = [{"session_id": 1, "report": {"report_status": "ready", "evidence_profile": [row, row]}}]
        self.assertEqual(compare_progress([row], prior)["comparisons"], [])
        self.assertEqual(len(compare_progress([row, row], prior)["comparisons"]), 1)
        self.assertEqual(compare_progress([{**row, "difficulty": "hard"}] * 2, prior)["comparisons"], [])
        self.assertEqual(evidence_profile([{"score": 8, "evidence_grounded": False}]), [])

    @patch("backend.services.long_answer_review.call_llm_stream")
    def test_long_answer_not_cut_on_a_timer_alone(self, llm):
        llm.return_value = '{"action":"redirect","reason":"focus","question":"What changed?"}'
        self.assertEqual(review_long_answer("Question", "Answer", 100)["action"], "continue")
        self.assertEqual(review_long_answer("Question", "Answer", 180)["action"], "redirect")


if __name__ == "__main__":
    unittest.main()
