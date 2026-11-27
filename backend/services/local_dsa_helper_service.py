"""
Local DSA helper powered by an Ollama-hosted LeetCode model.

This service is intentionally a tool/helper, not a second interviewer. It gives
structured private signals to the main planner; the planner remains the only
component allowed to decide what the candidate hears.
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from backend.services.langfuse_observability import (
    langfuse_observation,
    should_capture_langfuse_io,
    update_langfuse_observation,
)
from backend.services.llm_client import _cost_details, _get_langfuse_client

logger = logging.getLogger("interviewer.local_dsa_helper")


DEFAULT_MODEL = "hf.co/Kgsgun/speed-trained-2b-dsa-solver-GGUF:Q4_K_M"


def _clean_json_text(text: str) -> str:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"```$", "", text).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text


def _safe_list(value: Any, limit: int = 5) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip()[:240] for item in value[:limit] if str(item).strip()]


class LocalDsaHelperService:
    def __init__(self) -> None:
        self.enabled = os.environ.get("LOCAL_DSA_HELPER_ENABLED", "true").lower() not in {"0", "false", "no"}
        self.base_url = os.environ.get("LOCAL_DSA_HELPER_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        self.model = os.environ.get("LOCAL_DSA_HELPER_MODEL", DEFAULT_MODEL)
        self.timeout = float(os.environ.get("LOCAL_DSA_HELPER_TIMEOUT_SECONDS", "10"))

    def analyze_question(self, question: Dict[str, Any]) -> Dict[str, Any]:
        fallback = {
            "has_signal": False,
            "approach_outline": "",
            "ideal_complexity": "",
            "clarifying_questions": [],
            "edge_cases": [],
            "hint_ladder": [],
            "interviewer_focus": [],
            "source": "fallback",
        }
        title = question.get("title") or "Coding Problem"
        prompt = f"""
You are a DSA interview assistant. Analyze this LeetCode-style problem for the private planner.
Do not solve with code. Do not include markdown. Return strict JSON only.

QUESTION TITLE: {title}
DIFFICULTY: {question.get("difficulty") or "medium"}
TOPICS: {", ".join(question.get("topics") or [])}
STATEMENT:
{str(question.get("content") or "")[:3000]}

Return JSON exactly:
{{
  "has_signal": true,
  "approach_outline": "one concise private outline",
  "ideal_complexity": "time/space target if known",
  "clarifying_questions": ["at most 3 interviewer clarifications"],
  "edge_cases": ["at most 4 edge cases"],
  "hint_ladder": ["gentle hint", "stronger hint", "final conceptual hint"],
  "interviewer_focus": ["what to listen for"]
}}
"""
        parsed = self._generate_json(prompt, fallback, max_tokens=420)
        parsed["clarifying_questions"] = _safe_list(parsed.get("clarifying_questions"), 3)
        parsed["edge_cases"] = _safe_list(parsed.get("edge_cases"), 4)
        parsed["hint_ladder"] = _safe_list(parsed.get("hint_ladder"), 3)
        parsed["interviewer_focus"] = _safe_list(parsed.get("interviewer_focus"), 5)
        return parsed

    def analyze_code_snapshot(
        self,
        *,
        question: Dict[str, Any],
        code: str,
        explanation: str,
        language: str,
        previous_observation: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        fallback = {
            "has_signal": False,
            "approach_type": "unknown",
            "is_optimal": None,
            "has_flaw": False,
            "flaw_type": "",
            "progress_state": "insufficient_signal",
            "safe_hint": "",
            "planner_note": "No reliable DSA signal from this snapshot.",
            "confidence": 0.0,
            "should_intervene": False,
            "source": "fallback",
        }
        prompt = f"""
You are a strict DSA code observer for an interview planner. Inspect the candidate's current code.
Return JSON only. Do not output code. Do not reveal the full solution.

QUESTION:
Title: {question.get("title") or "Coding Problem"}
Difficulty: {question.get("difficulty") or "medium"}
Statement: {str(question.get("content") or "")[:2200]}

LANGUAGE: {language}
CANDIDATE NOTES:
{(explanation or "")[:1000]}

CURRENT CODE:
{(code or "")[-4500:]}

PREVIOUS OBSERVATION:
{json.dumps(previous_observation or {}, ensure_ascii=False)[:1000]}

Classify the direction. Incomplete code is normal and is not by itself a reason to interrupt.
Recommend intervention only for a clear material conceptual flaw, strong evidence of being stuck across observations,
or a small high-value edge-case nudge. Prefer should_intervene=false when the candidate is making progress.

Return JSON exactly:
{{
  "has_signal": true,
  "approach_type": "brute_force | optimal | near_optimal | wrong_direction | incomplete | unknown",
  "is_optimal": true,
  "has_flaw": false,
  "flaw_type": "none | edge_case | complexity | logic | syntax | wrong_problem | incomplete",
  "progress_state": "short phrase",
  "safe_hint": "one mild interviewer hint, no code",
  "planner_note": "private note for planner",
  "confidence": 0.0,
  "should_intervene": false
}}
"""
        parsed = self._generate_json(prompt, fallback, max_tokens=360)
        parsed["approach_type"] = str(parsed.get("approach_type") or "unknown")[:40]
        parsed["flaw_type"] = str(parsed.get("flaw_type") or "")[:40]
        parsed["progress_state"] = str(parsed.get("progress_state") or "")[:120]
        parsed["safe_hint"] = self._strip_solution_leak(str(parsed.get("safe_hint") or ""))[:260]
        parsed["planner_note"] = self._strip_solution_leak(str(parsed.get("planner_note") or ""))[:500]
        try:
            parsed["confidence"] = max(0.0, min(1.0, float(parsed.get("confidence", 0.0))))
        except (TypeError, ValueError):
            parsed["confidence"] = 0.0
        parsed["should_intervene"] = bool(parsed.get("should_intervene")) and bool(parsed.get("safe_hint"))
        return parsed

    def planner_query(
        self,
        *,
        task: str,
        question: Dict[str, Any],
        code: str = "",
        transcript: str = "",
        extra_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        fallback = {
            "has_signal": False,
            "task": task,
            "issue": "",
            "error_category": "",
            "relevant_location": "",
            "next_check": "",
            "safe_to_show": "",
            "planner_note": "No reliable helper answer.",
            "leak_risk": "low",
            "confidence": 0.0,
            "source": "fallback",
        }
        task_rules = ""
        if task == "run_submit_interviewer_feedback":
            task_rules = """
For an unsuccessful run or submit, diagnose the most likely root cause from the actual code and complete execution evidence.
Identify the useful error category, relevant code location when supported, and exactly one next debugging check.
You may use compiler line/column data and expected-versus-actual values in private fields. Do not copy a full stack trace or compiler dump into safe_to_show.
Never put hidden test inputs, expected outputs, actual outputs, or generated harness details in safe_to_show.
safe_to_show must be one calm conceptual hint, not replacement code and not a complete solution.
For a successful sample run, confirm the visible result without inventing hidden-test claims.
"""
        elif task in {"candidate_turn_support", "planner_on_demand"}:
            task_rules = """
Answer only the planner's requested technical DSA question. Analyze the current code when code is present.
For a hint request, choose the mildest hint that addresses the candidate's current blocker and account for previous hints.
For approach, correctness, complexity, optimization, or debugging questions, give the planner precise private analysis plus one safe candidate-facing nudge.
Do not produce replacement code, a complete solution, or a new unrelated interview question.
"""
        prompt = f"""
You are a DSA helper tool for a planner. Answer ONLY the requested private task.
No markdown. No code solution. If user wants a full answer, provide conceptual guidance only.

TASK: {task}
QUESTION: {question.get("title") or "Coding Problem"}
STATEMENT: {str(question.get("content") or "")[:2200]}
CURRENT CODE:
{(code or "")[-5000:]}
TRANSCRIPT:
{(transcript or "")[-1800:]}
EXTRA:
{json.dumps(extra_context or {}, ensure_ascii=False)[:5000]}

TASK-SPECIFIC RULES:
{task_rules}

Return JSON exactly:
{{
  "has_signal": true,
  "task": "{task}",
  "issue": "precise private technical finding",
  "error_category": "compile | runtime | wrong_result | timeout | approach | complexity | none",
  "relevant_location": "line, expression, or concept when supported",
  "next_check": "one concrete private next check",
  "safe_to_show": "one concise hint or clarification the planner may say",
  "planner_note": "private analysis",
  "leak_risk": "low | medium | high",
  "confidence": 0.0
}}
"""
        parsed = self._generate_json(prompt, fallback, max_tokens=300)
        parsed["issue"] = self._strip_solution_leak(str(parsed.get("issue") or ""))[:500]
        parsed["error_category"] = str(parsed.get("error_category") or "")[:40]
        parsed["relevant_location"] = self._strip_solution_leak(str(parsed.get("relevant_location") or ""))[:240]
        parsed["next_check"] = self._strip_solution_leak(str(parsed.get("next_check") or ""))[:300]
        parsed["safe_to_show"] = self._strip_solution_leak(str(parsed.get("safe_to_show") or ""))[:280]
        parsed["planner_note"] = self._strip_solution_leak(str(parsed.get("planner_note") or ""))[:500]
        return parsed

    def review_successful_submission(
        self,
        *,
        question: Dict[str, Any],
        code: str,
        explanation: str,
        language: str,
        selected_difficulty: str,
        latest_observation: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return the one final DSA discussion the planner should hold after a correct submit."""
        fallback = {
            "has_signal": False,
            "needs_optimization_discussion": False,
            "followup_kind": "closing_check",
            "followup_question": "All tests pass, and this solution meets the expected level. Is there any trade-off or edge case you would like to mention before we close?",
            "planner_note": "Correct submission; acknowledge it and allow one final candidate note before closing.",
            "confidence": 0.0,
            "source": "fallback",
        }
        prompt = f"""
You are the private DSA reviewer for a live interview. The candidate's final submission passed all tests.
Decide the ONE final interviewer discussion needed before the segment ends.
Do not output code, solution steps, or markdown. Return strict JSON only.

QUESTION:
Title: {question.get("title") or "Coding Problem"}
Selected difficulty: {selected_difficulty or question.get("difficulty") or "medium"}
Statement: {str(question.get("content") or "")[:2200]}

LANGUAGE: {language}
CANDIDATE NOTES:
{(explanation or "")[:1000]}

FINAL CODE:
{(code or "")[-4500:]}

LATEST PRIVATE OBSERVATION:
{json.dumps(latest_observation or {}, ensure_ascii=False)[:1000]}

Rules:
1. Set needs_optimization_discussion=true only when the passed solution is clearly non-optimal or has a material tradeoff worth discussing for the selected difficulty. In that case, ask one concise optimization question.
2. When no optimization discussion is needed, say the solution meets the expected level and invite only one optional final note about trade-offs or edge cases. Do not turn this into another technical examination.
3. The followup_question must be one concise, natural interviewer sentence and must not ask the candidate to show, type, rewrite, run, or submit code.
4. The segment ends immediately after the candidate answers this one question, including when they decline or cannot improve the solution.

Return JSON exactly:
{{
  "has_signal": true,
  "needs_optimization_discussion": false,
  "followup_kind": "optimization | closing_check",
  "followup_question": "one final spoken question",
  "planner_note": "private reason for this choice",
  "confidence": 0.0
}}
"""
        parsed = self._generate_json(prompt, fallback, max_tokens=260)
        parsed["needs_optimization_discussion"] = bool(parsed.get("needs_optimization_discussion"))
        kind = str(parsed.get("followup_kind") or "closing_check")
        parsed["followup_kind"] = kind if kind in {"optimization", "closing_check"} else "closing_check"
        parsed["followup_question"] = self._strip_solution_leak(
            str(parsed.get("followup_question") or fallback["followup_question"])
        )[:320]
        parsed["planner_note"] = self._strip_solution_leak(str(parsed.get("planner_note") or ""))[:500]
        return parsed

    def _generate_json(self, prompt: str, fallback: Dict[str, Any], *, max_tokens: int) -> Dict[str, Any]:
        if not self.enabled:
            return dict(fallback, source="disabled")
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1, "num_predict": max_tokens},
        }
        request = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        tool_input = {"task": "private_dsa_analysis", "model": self.model, "max_tokens": max_tokens}
        if should_capture_langfuse_io():
            tool_input["prompt"] = prompt

        with langfuse_observation(
            "tool:ollama-dsa-helper",
            as_type="tool",
            input=tool_input,
            metadata={"provider": "ollama", "model": self.model, "local": True},
            tags=["interviewer", "tool", "ollama", "local-dsa-helper"],
        ) as tool:
            langfuse = _get_langfuse_client()
            generation_context = (
                langfuse.start_as_current_observation(
                    as_type="generation",
                    name="llm-ollama-dsa-helper",
                    model=self.model,
                    input={"prompt": prompt, "options": payload["options"]} if should_capture_langfuse_io() else tool_input,
                    metadata={"provider": "ollama", "local": True},
                )
                if langfuse
                else None
            )
            try:
                if generation_context:
                    with generation_context as generation:
                        with urllib.request.urlopen(request, timeout=self.timeout) as response:
                            body = json.loads(response.read().decode("utf-8"))
                        raw_text = body.get("response", "")
                        usage_details = {
                            "input": int(body.get("prompt_eval_count") or 0),
                            "output": int(body.get("eval_count") or 0),
                        }
                        usage_details["total"] = usage_details["input"] + usage_details["output"]
                        generation.update(
                            output=raw_text if should_capture_langfuse_io() else {"output_chars": len(raw_text)},
                            usage_details=usage_details,
                            cost_details=_cost_details("ollama", self.model, usage_details),
                        )
                else:
                    with urllib.request.urlopen(request, timeout=self.timeout) as response:
                        body = json.loads(response.read().decode("utf-8"))
                    raw_text = body.get("response", "")
                parsed = json.loads(_clean_json_text(raw_text))
                if not isinstance(parsed, dict):
                    raise ValueError("Ollama helper did not return a JSON object")
                parsed.setdefault("source", "local_dsa_helper")
                result = {**fallback, **parsed}
                update_langfuse_observation(tool, output=result if should_capture_langfuse_io() else {"has_signal": result.get("has_signal")})
                return result
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError) as exc:
                update_langfuse_observation(tool, level="ERROR", status_message=str(exc)[:500])
                logger.warning("[LocalDSA] helper unavailable or invalid JSON: %s", exc)
                return dict(fallback)

    @staticmethod
    def _strip_solution_leak(text: str) -> str:
        text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        text = re.sub(r"\b(class\s+Solution|def\s+\w+\(|public\s+\w+\s+\w+\()", "[code omitted]", text)
        return " ".join(text.split())


local_dsa_helper_service = LocalDsaHelperService()
