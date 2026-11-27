import hashlib
from typing import Any, Dict


def dsa_code_revision(code: str, explanation: str, language: str) -> str:
    content = f"{language}\0{code}\0{explanation}".encode("utf-8", errors="replace")
    return hashlib.sha256(content).hexdigest()[:16]


def candidate_execution_result(result: Dict[str, Any], *, submit: bool) -> Dict[str, Any]:
    """Return execution evidence that is safe to expose to a candidate.

    Final submissions run hidden cases. Their inputs, expected values, harness output,
    and raw stdout stay server-side for the evaluator and DSA helper.
    """
    safe_keys = {
        "status",
        "all_passed",
        "message",
        "executor",
        "language",
        "submit_count",
        "submit_limit",
        "execution_action",
        "final_submission",
        "passed",
        "total",
        "time",
        "memory",
    }
    if not submit:
        safe_keys.update({"stderr", "compile_output"})
    public = {key: result.get(key) for key in safe_keys if key in result}
    rows = result.get("results") or []
    if submit:
        if result.get("status") not in {"passed", "wrong_answer", "submit_limit_reached"}:
            public["message"] = "The submission could not be evaluated. The interviewer received the private diagnostic."
        public["results"] = [
            {
                "name": row.get("name") or f"Test {index + 1}",
                "passed": bool(row.get("passed")),
                "status": row.get("status"),
            }
            for index, row in enumerate(rows)
            if isinstance(row, dict)
        ]
    else:
        # Run only executes visible examples, so their diagnostic details are useful.
        public["results"] = rows
    return public
