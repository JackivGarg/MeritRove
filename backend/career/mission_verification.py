"""Safe evidence-contract checks for Career Mission submissions.

This module intentionally does *not* clone repositories, invoke package
managers, render deployment URLs, or run submitted code in the FastAPI worker.
Those operations belong to a separately provisioned disposable sandbox.  The
prototype records exactly what it checked so a card never implies stronger
verification than was actually performed.
"""

from __future__ import annotations

from typing import Any


def _check(key: str, label: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"key": key, "label": label, "passed": bool(passed), "detail": detail}


def verify_submission_contract(contract: dict[str, Any], submission: dict[str, Any]) -> dict[str, Any]:
    """Evaluate only data the API can verify without executing untrusted code."""
    declared_files = {str(item).casefold(): str(item) for item in submission.get("declared_files", [])}
    required_paths = [str(item) for item in contract.get("required_paths", []) if str(item).strip()]
    minimum_files = max(0, int(contract.get("minimum_declared_files") or 0))
    missing_paths = [path for path in required_paths if path.casefold() not in declared_files]
    checks = [
        _check("repository", "Public GitHub repository", bool(submission.get("repository_url")), "Pinned public GitHub repository URL supplied."),
        _check("commit", "Pinned commit", bool(submission.get("commit_sha")), "Immutable Git commit SHA supplied."),
        _check("deployment", "Deployment evidence", bool(submission.get("deployment_url")), "HTTPS deployment/report URL supplied; it is not fetched by the API."),
        _check("demo", "Demo video", bool(submission.get("demo_url")), "Approved video host URL supplied."),
        _check(
            "file_count",
            "Declared file count",
            len(declared_files) >= minimum_files,
            f"{len(declared_files)} declared file(s); mission requires at least {minimum_files}.",
        ),
        _check(
            "required_paths",
            "Required file names",
            not missing_paths,
            "All required paths declared." if not missing_paths else f"Missing required path(s): {', '.join(missing_paths)}.",
        ),
        _check("reflection", "Build reflection", len(str(submission.get("reflection") or "").strip()) >= 24, "Reflection supplied with the submission."),
    ]
    complete = all(item["passed"] for item in checks)
    return {
        "state": "evidence_ready" if complete else "needs_attention",
        "checks": checks,
        "execution": {
            "state": "not_configured",
            "detail": "No untrusted repository code was executed by the application server. A dedicated isolated runner is required for build/test execution.",
        },
        "limitations": [
            "Required paths are a candidate-declared manifest in this local prototype.",
            "Repository ownership, file contents, build output, and authorship are not asserted until a dedicated sandbox verifier is connected.",
        ],
    }
