import json
import logging
import time
from typing import Any, Dict, Optional

from backend.services.interview_persistence_service import (
    get_dsa_submit_count,
    log_event,
    record_dsa_execution,
    reserve_dsa_submit,
    save_dsa_snapshot,
    upsert_dsa_attempt,
)
from backend.services.code_execution_service import code_execution_service
from backend.services.langfuse_observability import (
    langfuse_observation,
    should_capture_langfuse_io,
    update_langfuse_observation,
)
from backend.services.curated_leetcode_service import curated_leetcode_service
from backend.services.dsa_flow_utils import candidate_execution_result, dsa_code_revision
from backend.services.leetcode_service import leetcode_lookup_service

logger = logging.getLogger("interviewer.dsa")

MAX_SUBMITS_PER_INTERVIEW = 5


class DsaSessionService:
    def __init__(self):
        self.active_questions: dict[int, Dict[str, Any]] = {}
        self.started_at: dict[int, float] = {}

    def select_question(
        self,
        *,
        session_id: int,
        company: Optional[str] = None,
        difficulty: str = "medium",
        preferred_topics: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        normalized_company = (company or "").strip().lower().replace(" ", "_")
        question: Dict[str, Any] = {}

        # Company Mode must use the selected company's bank as the primary source.
        # The curated shared set remains the fallback for non-company modes or sparse banks.
        if normalized_company:
            try:
                grouped = leetcode_lookup_service.get_company_questions(normalized_company, limit_per_difficulty=3)
            except Exception as exc:
                logger.warning("[DSA] LeetCode lookup failed for %s: %s", normalized_company, exc)
                grouped = {"easy": [], "medium": [], "hard": []}

            candidates = grouped.get(difficulty) or grouped.get("medium") or grouped.get("easy") or grouped.get("hard") or []
            question = candidates[0] if candidates else {}

        if not question:
            question = curated_leetcode_service.select_question(
                difficulty=difficulty,
                preferred_topics=preferred_topics,
                session_key=str(session_id),
            )

        if not question:
            question = {
                "question_id": "",
                "title": "Two Sum",
                "difficulty": "easy",
                "content": "Given an array of integers nums and an integer target, return indices of the two numbers such that they add up to target.",
                "signature": "twoSum(nums: int[], target: int) -> int[]",
                "starter_code": {
                    "python": "class Solution:\n    def twoSum(self, nums, target):\n        pass",
                    "java": "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        \n    }\n}",
                },
                "test_cases": "",
                "visible_test_cases": [],
            }
        self.active_questions[session_id] = question
        self.started_at[session_id] = time.time()
        upsert_dsa_attempt(session_id=session_id, question=question)
        log_event(
            session_id=session_id,
            event_type="dsa_question_selected",
            actor="system",
            payload={
                "question_id": question.get("question_id"),
                "title": question.get("title"),
                "difficulty": question.get("difficulty"),
                "company": normalized_company or None,
            },
        )
        return question

    def get_question(self, session_id: int) -> Optional[Dict[str, Any]]:
        return self.active_questions.get(session_id)

    def register_prepared_question(self, *, session_id: int, question: Dict[str, Any]) -> Dict[str, Any]:
        """Attach a question prepared before the WebSocket starts."""
        self.active_questions[session_id] = question
        self.started_at.setdefault(session_id, time.time())
        upsert_dsa_attempt(session_id=session_id, question=question)
        return question

    def snapshot_code(
        self,
        *,
        session_id: int,
        code: str,
        explanation: str = "",
        language: str = "python",
        code_revision: str = "",
    ) -> None:
        question = self.active_questions.get(session_id) or {}
        save_dsa_snapshot(
            session_id=session_id,
            question=question,
            language=language,
            code_snapshot=code,
            explanation=explanation,
            code_revision=code_revision,
        )

    def run_code(
        self,
        *,
        session_id: int,
        code: str,
        explanation: str = "",
        language: str = "python",
        submit: bool = False,
        langfuse_session_id: str | None = None,
    ) -> Dict[str, Any]:
        question = self.active_questions.get(session_id) or {}
        code_revision = dsa_code_revision(code, explanation, language)
        submit_count = get_dsa_submit_count(session_id)
        reservation = reserve_dsa_submit(session_id, limit=MAX_SUBMITS_PER_INTERVIEW) if submit else None
        if submit and not reservation.get("reserved"):
            submit_count = int(reservation.get("submit_count") or submit_count)
            result = {
                "status": "submit_limit_reached",
                "all_passed": False,
                "message": f"Submit limit reached ({MAX_SUBMITS_PER_INTERVIEW}/{MAX_SUBMITS_PER_INTERVIEW}). You can still discuss and improve your code.",
                "executor": getattr(code_execution_service, "base_url", "code_executor"),
                "language": language,
                "submit_count": submit_count,
                "submit_limit": MAX_SUBMITS_PER_INTERVIEW,
                "results": [],
            }
            return result

        test_config = self._parse_test_cases(question)
        tool_input: Dict[str, Any] = {
            "action": "submit" if submit else "run",
            "language": language,
            "include_hidden_tests": submit,
            "executor": getattr(code_execution_service, "base_url", "code_executor"),
        }
        if should_capture_langfuse_io():
            tool_input.update({"code": code, "explanation": explanation, "test_config": test_config})
        with langfuse_observation(
            "tool:code-execution",
            as_type="tool",
            input=tool_input,
            metadata={"interview_session_id": session_id, "language": language, "action": tool_input["action"]},
            tags=["interviewer", "tool", "code-execution", tool_input["action"]],
            session_id=langfuse_session_id,
            trace_name=f"code-{tool_input['action']}",
        ) as tool:
            try:
                result = code_execution_service.execute_tests(
                    code=code,
                    language=language,
                    test_config=test_config,
                    include_hidden=submit,
                )
            except Exception as exc:
                logger.warning("[DSA] Code execution failed: %s", exc)
                result = {
                    "status": "execution_error",
                    "all_passed": False,
                    "message": str(exc),
                    "executor": "code_executor",
                    "language": language,
                    "results": [],
                }
            update_langfuse_observation(tool, output=result, level="ERROR" if result.get("status") == "execution_error" else "DEFAULT")

        new_submit_count = int(reservation["submit_count"]) if submit else submit_count
        result["submit_count"] = new_submit_count
        result["submit_limit"] = MAX_SUBMITS_PER_INTERVIEW
        # The client must distinguish a passing sample run from a passing final submit.
        result["execution_action"] = "submit" if submit else "run"
        result["final_submission"] = bool(submit and result.get("all_passed"))
        record_dsa_execution(
            session_id=session_id,
            code=code,
            explanation=explanation,
            result=result,
            language=language,
            code_revision=code_revision,
            submit=submit,
            submit_reserved=submit,
        )
        return result

    @staticmethod
    def candidate_result(result: Dict[str, Any], *, submit: bool) -> Dict[str, Any]:
        return candidate_execution_result(result, submit=submit)

    def complete_segment(self, *, session_id: int, next_action: str = "continue_normal") -> Dict[str, Any]:
        elapsed = round(time.time() - self.started_at.get(session_id, time.time()), 2)
        payload = {
            "elapsed_seconds": elapsed,
            "next_action": next_action,
            "message": "DSA segment complete.",
        }
        log_event(session_id=session_id, event_type="dsa_segment_complete", actor="system", payload=payload)
        self.release_session(session_id)
        return payload

    def release_session(self, session_id: int) -> None:
        self.active_questions.pop(session_id, None)
        self.started_at.pop(session_id, None)

    def _parse_test_cases(self, question: Dict[str, Any]) -> Dict[str, Any]:
        raw = question.get("test_cases") or ""
        if isinstance(raw, dict):
            return raw
        if not raw:
            return self._fallback_test_cases(question)
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
            return self._fallback_test_cases(question)
        except json.JSONDecodeError:
            logger.warning("[DSA] Could not parse test_cases for question_id=%s", question.get("question_id"))
            return self._fallback_test_cases(question)

    def _fallback_test_cases(self, question: Dict[str, Any]) -> Dict[str, Any]:
        title = (question.get("title") or "").strip().lower()
        if title == "two sum" or question.get("question_id") in {"1", 1, ""}:
            return {
                "class_name": "Solution",
                "function_name": "twoSum",
                "public": [
                    {"input": [[2, 7, 11, 15], 9], "expected": [0, 1]},
                    {"input": [[3, 2, 4], 6], "expected": [1, 2]},
                ],
                "hidden": [
                    {"input": [[3, 3], 6], "expected": [0, 1]},
                ],
            }
        return {"class_name": "Solution", "function_name": None, "public": [], "hidden": []}


dsa_session_service = DsaSessionService()
