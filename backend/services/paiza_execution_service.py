import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict

from dotenv import load_dotenv

from backend.services.judge0_execution_service import Judge0ExecutionService

load_dotenv()

logger = logging.getLogger("interviewer.paiza")


class PaizaExecutionService(Judge0ExecutionService):
    """Runs the existing LeetCode harness through paiza.IO on RapidAPI."""

    def __init__(self):
        super().__init__()
        self.base_url = os.getenv("PAIZA_RAPIDAPI_BASE_URL", "https://paiza-io.p.rapidapi.com").rstrip("/")
        self.rapidapi_key = os.getenv("RAPIDAPI_KEY", "").strip()
        self.rapidapi_host = os.getenv("PAIZA_RAPIDAPI_HOST", "paiza-io.p.rapidapi.com").strip()
        self.paiza_api_key = os.getenv("PAIZA_API_KEY", "guest").strip() or "guest"
        self.poll_interval_seconds = float(os.getenv("PAIZA_POLL_INTERVAL_SECONDS", "0.75"))

    def execute_tests(
        self,
        *,
        code: str,
        language: str,
        test_config: Dict[str, Any],
        include_hidden: bool,
        timeout_seconds: float = 8.0,
    ) -> Dict[str, Any]:
        language = self.normalize_language(language)
        cases = self._select_cases(test_config, include_hidden)
        if not cases:
            return {
                "status": "testcases_missing",
                "all_passed": False,
                "message": "No test cases are configured for this question yet.",
                "executor": "paiza",
                "language": language,
                "results": [],
            }

        source = self._build_source(code=code, language=language, test_config=test_config, cases=cases)
        details = self._run(source_code=source, language=language, timeout_seconds=timeout_seconds)
        return self._normalize_details(details, language=language, case_count=len(cases))

    def health(self) -> Dict[str, Any]:
        return {
            "executor": "paiza",
            "base_url": self.base_url,
            "host": self.rapidapi_host,
            "configured": bool(self.rapidapi_key),
        }

    def _run(self, *, source_code: str, language: str, timeout_seconds: float) -> Dict[str, Any]:
        if not self.rapidapi_key:
            raise RuntimeError("RAPIDAPI_KEY is not configured for paiza.IO execution")

        create_payload = {
            "source_code": source_code,
            "language": self._paiza_language(language),
            "input": "",
            "api_key": self.paiza_api_key,
        }
        created = self._request_json("POST", "/runners/create", payload=create_payload)
        runner_id = created.get("id")
        if not runner_id:
            raise RuntimeError(f"paiza.IO did not return a runner id: {created}")

        deadline = time.time() + max(timeout_seconds + 4.0, 10.0)
        status_payload: Dict[str, Any] = {}
        while time.time() < deadline:
            status_payload = self._request_json(
                "GET",
                "/runners/get_status",
                query={"id": runner_id, "api_key": self.paiza_api_key},
            )
            if status_payload.get("status") == "completed":
                break
            time.sleep(self.poll_interval_seconds)
        else:
            return {
                "status": "timeout",
                "stdout": "",
                "stderr": "",
                "build_stderr": "",
                "time": None,
                "memory": None,
                "runner_id": runner_id,
                "paiza_status": status_payload,
            }

        details = self._request_json(
            "GET",
            "/runners/get_details",
            query={"id": runner_id, "api_key": self.paiza_api_key},
        )
        details["runner_id"] = runner_id
        details["paiza_status"] = status_payload
        return details

    def _normalize_details(self, details: Dict[str, Any], *, language: str, case_count: int) -> Dict[str, Any]:
        stdout = (details.get("stdout") or "").strip()
        stderr = (details.get("stderr") or "").strip()
        compile_output = (
            details.get("build_stderr")
            or details.get("build_stdout")
            or details.get("compile_output")
            or ""
        ).strip()

        if details.get("status") == "timeout":
            return {
                "status": "timeout",
                "all_passed": False,
                "message": "Execution timed out. Check for an infinite loop or very slow approach.",
                "executor": "paiza",
                "language": language,
                "stdout": stdout,
                "stderr": stderr,
                "compile_output": compile_output,
                "results": [],
            }

        if compile_output:
            return {
                "status": "compilation_error",
                "all_passed": False,
                "message": self._compact_error(compile_output, "Compilation failed."),
                "executor": "paiza",
                "language": language,
                "stdout": stdout,
                "stderr": stderr,
                "compile_output": compile_output,
                "results": [],
            }

        parsed = self._parse_stdout(stdout, case_count)
        if parsed is None:
            if not stdout and not stderr and not compile_output:
                return {
                    "status": "timeout",
                    "all_passed": False,
                    "message": "Execution stopped without producing test results. This usually means a timeout or infinite loop.",
                    "executor": "paiza",
                    "language": language,
                    "paiza_status": details.get("paiza_status"),
                    "time": details.get("time"),
                    "memory": details.get("memory"),
                    "stdout": stdout,
                    "stderr": stderr,
                    "compile_output": compile_output,
                    "results": [],
                }
            status = "runtime_error" if stderr else "execution_error"
            return {
                "status": status,
                "all_passed": False,
                "message": self._compact_error(stderr or stdout, "Could not read test results from the executor."),
                "executor": "paiza",
                "language": language,
                "paiza_status": details.get("paiza_status"),
                "time": details.get("time"),
                "memory": details.get("memory"),
                "stdout": stdout,
                "stderr": stderr,
                "compile_output": compile_output,
                "results": [],
            }

        all_passed = bool(parsed.get("all_passed"))
        passed = int(parsed.get("passed") or 0)
        total = int(parsed.get("total") or case_count)
        return {
            "status": "passed" if all_passed else "wrong_answer",
            "all_passed": all_passed,
            "message": f"{passed}/{total} test cases passed.",
            "executor": "paiza",
            "language": language,
            "paiza_status": details.get("paiza_status"),
            "time": details.get("time"),
            "memory": details.get("memory"),
            "stdout": stdout,
            "stderr": stderr,
            "compile_output": compile_output,
            "passed": passed,
            "total": total,
            "results": parsed.get("results", []),
        }

    def _parse_stdout(self, stdout: str, case_count: int) -> Dict[str, Any] | None:
        if not stdout:
            return None
        for line in reversed(stdout.splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict) and "results" in parsed:
                parsed.setdefault("total", case_count)
                return parsed
        return None

    def _request_json(self, method: str, path: str, payload: Dict[str, Any] | None = None, query: Dict[str, Any] | None = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-RapidAPI-Key": self.rapidapi_key,
                "X-RapidAPI-Host": self.rapidapi_host,
            },
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"paiza.IO HTTP {exc.code}: {body}") from exc

    def _paiza_language(self, language: str) -> str:
        return {
            "python": "python3",
            "java": "java",
            "cpp": "cpp",
        }[language]

    def _compact_error(self, text: str, fallback: str) -> str:
        cleaned = " ".join((text or "").split())
        if not cleaned:
            return fallback
        return cleaned[:500]


paiza_execution_service = PaizaExecutionService()
