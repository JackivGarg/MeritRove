import unittest
from unittest.mock import patch

from backend.services.evaluation_service import EvaluationService, _loads_json_object
from backend.services.llm_client import _truncate_prompt
from backend.services.post_interview_chat_service import _question_intent, _select_cached_chunks
from backend.services.post_interview_report_service import _report_readiness
from backend.services.resume_review_service import _ats_baseline, _normalize_resume_review


class ReportReliabilityTests(unittest.TestCase):
    def test_prompt_truncation_preserves_contract_at_tail(self):
        prompt = "EVIDENCE\n" + ("x" * 9000) + "\nREQUIRED_JSON_SCHEMA"
        result = _truncate_prompt(prompt, "system", tag="test")

        self.assertTrue(result.startswith("EVIDENCE"))
        self.assertTrue(result.endswith("REQUIRED_JSON_SCHEMA"))
        self.assertIn("middle evidence truncated", result)

    def test_resume_normalizer_fills_missing_action_contract(self):
        extracted = {
            "sections_found": ["skills", "education"],
            "emails": ["candidate@example.com"],
            "phones": [],
            "impact_bullets": ["Built an API that reduced latency by 30%."],
            "llm_context": "Python FastAPI experience and projects",
        }
        baseline = _ats_baseline(extracted, {"title": "Python Engineer", "skills_required": "Python FastAPI"})
        fallback = {
            "ats_score": baseline["ats_score"],
            "ats_dimensions": baseline["ats_dimensions"],
            "matched_keywords": baseline["matched_keywords"],
            "keyword_gaps": [],
            "target_keywords_considered": baseline["target_keywords_considered"],
            "extracted": extracted,
            "suggestions": ["Add measurable outcomes."],
            "what_to_add": ["Add role-specific evidence."],
            "what_to_remove": ["Remove unsupported claims."],
            "what_to_shorten": ["Shorten the summary."],
            "job_fit": "Needs manual review.",
            "overall_resume_quality": "Needs manual review.",
            "summary": "Fallback summary.",
            "ats_notes": "Estimate only.",
            "strengths": [],
            "interview_resume_risks": [],
            "rewrite_examples": [],
            "action_items": [],
        }

        normalized = _normalize_resume_review({"candidate_assessment": {}}, fallback, baseline)

        self.assertTrue(normalized["what_to_add"])
        self.assertTrue(normalized["what_to_remove"])
        self.assertTrue(normalized["action_items"])
        self.assertEqual(normalized["score_label"], "Resume quality score")

    def test_readiness_does_not_treat_resume_alone_as_interview_evidence(self):
        context = {"events": [], "dsa_attempts": [], "resume_review": {"ats_score": 80}}
        readiness = _report_readiness(context, [])
        self.assertFalse(readiness["ready"])

    def test_readiness_accepts_substantial_conversation(self):
        transcript = [
            {"role": "assistant", "content": "Question one"},
            {"role": "user", "content": "I designed the service with queues and measured latency under peak traffic."},
            {"role": "assistant", "content": "Question two"},
            {"role": "user", "content": "I compared two database designs and selected indexing based on query patterns."},
            {"role": "user", "content": "I then added monitoring and reduced production failures through staged rollouts."},
        ]
        readiness = _report_readiness({"events": [], "dsa_attempts": []}, transcript)
        self.assertTrue(readiness["ready"])

    def test_nested_evaluator_json_is_rejected_instead_of_becoming_needs_review(self):
        history = [
            {"role": "assistant", "content": "Question"},
            {"role": "user", "content": "This is a substantial grounded answer with enough words for evaluation."},
            {"role": "user", "content": "This is another substantial grounded answer with enough words for evaluation."},
            {"role": "user", "content": "This is a third substantial grounded answer with enough words for evaluation."},
        ]
        with patch("backend.services.evaluation_service.call_gemini", return_value='{"evaluation":{"technical":{"score":8}}}'):
            report = EvaluationService().evaluate_interview(history, {"title": "Engineer"}, {"name": "Candidate"})

        self.assertEqual(report["verdict"], "Evidence Limited")
        self.assertNotEqual(report["verdict"], "Needs Review")

    def test_evaluator_parser_ignores_reasoning_block_braces(self):
        raw = '<think>compare {bad: example}</think>\n```json\n{"technical_score": 7, "verdict": "Needs Practice"}\n```'
        parsed = _loads_json_object(raw)
        self.assertEqual(parsed["technical_score"], 7)

    def test_grounded_answer_coaching_is_a_ready_practice_report(self):
        service = EvaluationService()
        normalized = service._normalize_report(
            {
                "technical_score": 6.5,
                "behavioral_score": None,
                "confidence_score": None,
                "verdict": "Evidence Limited",
                "answer_review": [{"question": "How would you retry?", "candidate_answer_excerpt": "Use retries."}],
            },
            {},
        )
        self.assertEqual(normalized["verdict"], "Needs Practice")

    def test_chat_retrieval_changes_with_question_intent(self):
        chunks = [
            {"chunk_type": "resume_review", "content": "Skills section omits PostgreSQL evidence and should be edited."},
            {"chunk_type": "transcript", "content": "Question about retries. Candidate described exponential backoff clearly."},
            {"chunk_type": "report", "content": "The strongest answer explained retry backoff and monitoring."},
        ]
        resume_chunks = _select_cached_chunks(chunks, "Which resume section should I edit first for ATS?", limit=1)
        answer_chunks = _select_cached_chunks(chunks, "What was my strongest interview answer and why?", limit=1)
        self.assertEqual(_question_intent("Which resume section should I edit first for ATS?"), "resume")
        self.assertEqual(resume_chunks[0]["chunk_type"], "resume_review")
        self.assertNotEqual(resume_chunks[0]["content"], answer_chunks[0]["content"])


if __name__ == "__main__":
    unittest.main()
