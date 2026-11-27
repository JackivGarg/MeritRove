import json
import logging
import os
import textwrap
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

logger = logging.getLogger("interviewer.judge0")


LANGUAGE_ALIASES = {
    "py": "python",
    "python3": "python",
    "python": "python",
    "java": "java",
    "cpp": "cpp",
    "c++": "cpp",
    "cplusplus": "cpp",
}


class Judge0ExecutionService:
    """Runs LeetCode-style Solution methods against testcase JSON via Judge0."""

    def __init__(self):
        self.base_url = os.getenv("JUDGE0_BASE_URL", "http://localhost:2358").rstrip("/")
        self.language_ids = {
            "python": int(os.getenv("JUDGE0_PYTHON_LANGUAGE_ID", "71")),
            "cpp": int(os.getenv("JUDGE0_CPP_LANGUAGE_ID", "54")),
            "java": int(os.getenv("JUDGE0_JAVA_LANGUAGE_ID", "62")),
        }

    def normalize_language(self, language: str) -> str:
        normalized = LANGUAGE_ALIASES.get((language or "python").strip().lower())
        if not normalized:
            raise ValueError(f"Unsupported language: {language}")
        return normalized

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
                "executor": "judge0",
                "language": language,
                "results": [],
            }

        source = self._build_source(code=code, language=language, test_config=test_config, cases=cases)
        submission = self._submit(source_code=source, language=language, timeout_seconds=timeout_seconds)
        return self._normalize_submission(submission, language=language, case_count=len(cases))

    def health(self) -> Dict[str, Any]:
        return self._get("/about")

    def _select_cases(self, test_config: Dict[str, Any], include_hidden: bool) -> List[Dict[str, Any]]:
        public_cases = list(test_config.get("public") or test_config.get("sample") or [])
        hidden_cases = list(test_config.get("hidden") or [])
        selected = public_cases + hidden_cases if include_hidden else public_cases
        arg_types = list(test_config.get("arg_types") or [])
        return_type = test_config.get("return_type")
        return [self._normalize_case(case, index, arg_types, return_type) for index, case in enumerate(selected, start=1)]

    def _normalize_case(self, case: Dict[str, Any], index: int, arg_types: List[str], return_type: Optional[str]) -> Dict[str, Any]:
        args = case.get("input", case.get("args", []))
        if not isinstance(args, list):
            args = [args]
        return {
            "name": case.get("name") or f"Case {index}",
            "input": args,
            "arg_types": arg_types,
            "return_type": return_type,
            "expected": case.get("expected"),
            "unordered": bool(case.get("unordered", False)),
        }

    def _build_source(
        self,
        *,
        code: str,
        language: str,
        test_config: Dict[str, Any],
        cases: List[Dict[str, Any]],
    ) -> str:
        function_name = test_config.get("function_name")
        class_name = test_config.get("class_name") or "Solution"
        if not function_name:
            raise ValueError("test_cases.function_name is required")
        if language == "python":
            return self._build_python_source(code, class_name, function_name, cases)
        if language == "java":
            return self._build_java_source(code, class_name, function_name, cases)
        if language == "cpp":
            return self._build_cpp_source(code, class_name, function_name, cases)
        raise ValueError(f"Unsupported language: {language}")

    def _build_python_source(self, code: str, class_name: str, function_name: str, cases: List[Dict[str, Any]]) -> str:
        cases_json = json.dumps(cases, ensure_ascii=False)
        cases_literal = json.dumps(cases_json)
        return f"""{code}

import json
import traceback

_CASES = json.loads({cases_literal})

def _normalize(value, unordered=False):
    if unordered and isinstance(value, list):
        try:
            return sorted(value)
        except Exception:
            return value
    return value

class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next

def _list_to_linked(values):
    dummy = ListNode()
    current = dummy
    for value in values or []:
        current.next = ListNode(value)
        current = current.next
    return dummy.next

def _linked_to_list(node):
    out = []
    seen = 0
    while node is not None and seen < 10000:
        out.append(node.val)
        node = node.next
        seen += 1
    return out

def _build_arg(value, value_type):
    if value_type == "linked_list":
        return _list_to_linked(value)
    return value

def _serialize(value, value_type):
    if value_type == "linked_list":
        return _linked_to_list(value)
    return value

def _run_tests():
    results = []
    for case in _CASES:
        try:
            arg_types = case.get("arg_types") or []
            args = [_build_arg(value, arg_types[index] if index < len(arg_types) else None) for index, value in enumerate(case["input"])]
            actual = _serialize({class_name}().{function_name}(*args), case.get("return_type"))
            expected = case["expected"]
            passed = _normalize(actual, case.get("unordered")) == _normalize(expected, case.get("unordered"))
            results.append({{
                "name": case["name"],
                "passed": passed,
                "input": case["input"],
                "expected": expected,
                "actual": actual,
            }})
        except Exception as exc:
            results.append({{
                "name": case["name"],
                "passed": False,
                "input": case.get("input"),
                "expected": case.get("expected"),
                "error": str(exc),
                "traceback": traceback.format_exc(limit=2),
            }})
    print(json.dumps({{
        "all_passed": all(item.get("passed") for item in results),
        "passed": sum(1 for item in results if item.get("passed")),
        "total": len(results),
        "results": results,
    }}))

_run_tests()
"""

    def _build_java_source(self, code: str, class_name: str, function_name: str, cases: List[Dict[str, Any]]) -> str:
        case_blocks = []
        for index, case in enumerate(cases):
            arg_types = case.get("arg_types") or []
            args = ", ".join(
                self._java_literal(arg, arg_types[arg_index] if arg_index < len(arg_types) else None)
                for arg_index, arg in enumerate(case["input"])
            )
            expected_json = json.dumps(case["expected"], ensure_ascii=False)
            input_json = json.dumps(case["input"], ensure_ascii=False)
            case_blocks.append(
                textwrap.dedent(
                    f"""
                    try {{
                        Object actual = new {class_name}().{function_name}({args});
                        addResult(results, "{self._escape_java(case['name'])}", {json.dumps(input_json)}, {json.dumps(expected_json)}, toJson(actual), {str(case.get('unordered', False)).lower()});
                    }} catch (Throwable t) {{
                        addError(results, "{self._escape_java(case['name'])}", {json.dumps(input_json)}, {json.dumps(expected_json)}, t.toString());
                    }}
                    """
                )
            )
        return f"""
import java.util.*;

class ListNode {{
    int val;
    ListNode next;
    ListNode() {{}}
    ListNode(int val) {{ this.val = val; }}
    ListNode(int val, ListNode next) {{ this.val = val; this.next = next; }}
}}

{code}

class Main {{
    public static void main(String[] args) {{
        List<String> results = new ArrayList<>();
        {''.join(case_blocks)}
        int passed = 0;
        for (String item : results) {{
            if (item.contains("\\\"passed\\\":true")) passed++;
        }}
        System.out.println("{{\\\"all_passed\\\":" + (passed == results.size()) + ",\\\"passed\\\":" + passed + ",\\\"total\\\":" + results.size() + ",\\\"results\\\":[" + String.join(",", results) + "]}}");
    }}

    static void addResult(List<String> results, String name, String input, String expected, String actual, boolean unordered) {{
        boolean ok = normalizeJson(expected, unordered).equals(normalizeJson(actual, unordered));
        results.add("{{\\\"name\\\":" + quote(name) + ",\\\"passed\\\":" + ok + ",\\\"input\\\":" + input + ",\\\"expected\\\":" + expected + ",\\\"actual\\\":" + actual + "}}");
    }}

    static void addError(List<String> results, String name, String input, String expected, String error) {{
        results.add("{{\\\"name\\\":" + quote(name) + ",\\\"passed\\\":false,\\\"input\\\":" + input + ",\\\"expected\\\":" + expected + ",\\\"error\\\":" + quote(error) + "}}");
    }}

    static String normalizeJson(String value, boolean unordered) {{
        return unordered ? value.replace(" ", "") : value.replace(" ", "");
    }}

    static String quote(String value) {{
        return "\\\"" + value.replace("\\\\", "\\\\\\\\").replace("\\\"", "\\\\\\\"") + "\\\"";
    }}

    static String toJson(Object value) {{
        if (value == null) return "null";
        if (value instanceof int[]) return toJson((int[]) value);
        if (value instanceof long[]) return toJson((long[]) value);
        if (value instanceof boolean[]) return toJson((boolean[]) value);
        if (value instanceof String[]) return toJson((String[]) value);
        if (value instanceof int[][]) return toJson((int[][]) value);
        if (value instanceof char[][]) return toJson((char[][]) value);
        if (value instanceof char[]) return toJson((char[]) value);
        if (value instanceof ListNode) return toJson((ListNode) value);
        if (value instanceof List) return toJson((List<?>) value);
        if (value instanceof String) return quote((String) value);
        if (value instanceof Character) return quote(String.valueOf(value));
        return String.valueOf(value);
    }}
    static String toJson(int[] arr) {{ List<String> out = new ArrayList<>(); for (int v : arr) out.add(String.valueOf(v)); return "[" + String.join(",", out) + "]"; }}
    static String toJson(long[] arr) {{ List<String> out = new ArrayList<>(); for (long v : arr) out.add(String.valueOf(v)); return "[" + String.join(",", out) + "]"; }}
    static String toJson(boolean[] arr) {{ List<String> out = new ArrayList<>(); for (boolean v : arr) out.add(String.valueOf(v)); return "[" + String.join(",", out) + "]"; }}
    static String toJson(String[] arr) {{ List<String> out = new ArrayList<>(); for (String v : arr) out.add(quote(v)); return "[" + String.join(",", out) + "]"; }}
    static String toJson(char[] arr) {{ List<String> out = new ArrayList<>(); for (char v : arr) out.add(quote(String.valueOf(v))); return "[" + String.join(",", out) + "]"; }}
    static String toJson(int[][] arr) {{ List<String> out = new ArrayList<>(); for (int[] v : arr) out.add(toJson(v)); return "[" + String.join(",", out) + "]"; }}
    static String toJson(char[][] arr) {{ List<String> out = new ArrayList<>(); for (char[] v : arr) out.add(toJson(v)); return "[" + String.join(",", out) + "]"; }}
    static String toJson(List<?> arr) {{ List<String> out = new ArrayList<>(); for (Object v : arr) out.add(toJson(v)); return "[" + String.join(",", out) + "]"; }}
    static String toJson(ListNode node) {{ List<String> out = new ArrayList<>(); int guard = 0; while (node != null && guard < 10000) {{ out.add(String.valueOf(node.val)); node = node.next; guard++; }} return "[" + String.join(",", out) + "]"; }}
    static ListNode buildListNode(int[] values) {{ ListNode dummy = new ListNode(); ListNode current = dummy; for (int value : values) {{ current.next = new ListNode(value); current = current.next; }} return dummy.next; }}
}}
"""

    def _build_cpp_source(self, code: str, class_name: str, function_name: str, cases: List[Dict[str, Any]]) -> str:
        case_blocks = []
        for index, case in enumerate(cases):
            arg_decls = []
            arg_names = []
            for arg_index, arg in enumerate(case["input"]):
                arg_name = f"arg{index}_{arg_index}"
                arg_decls.append(f"auto {arg_name} = {self._cpp_literal(arg)};")
                arg_names.append(arg_name)
            expected_json = json.dumps(case["expected"], ensure_ascii=False)
            input_json = json.dumps(case["input"], ensure_ascii=False)
            case_blocks.append(
                textwrap.dedent(
                    f"""
                    try {{
                        {' '.join(arg_decls)}
                        auto actual = {class_name}().{function_name}({', '.join(arg_names)});
                        addResult(results, "{self._escape_cpp(case['name'])}", R"JSON({input_json})JSON", R"JSON({expected_json})JSON", toJson(actual), {str(case.get('unordered', False)).lower()});
                    }} catch (const exception& e) {{
                        addError(results, "{self._escape_cpp(case['name'])}", R"JSON({input_json})JSON", R"JSON({expected_json})JSON", e.what());
                    }}
                    """
                )
            )
        return f"""
#include <bits/stdc++.h>
using namespace std;

string toJson(const string& value);
string toJson(const char* value);
string toJson(bool value);
string toJson(int value);
string toJson(long long value);
string toJson(double value);
template <typename T> string toJson(const vector<T>& values);

{code}

string quoteJson(const string& value) {{
    string out = "\\"";
    for (char c : value) {{
        if (c == '\\\\' || c == '"') out += '\\\\';
        out += c;
    }}
    out += "\\"";
    return out;
}}

template <typename T>
string toJson(const vector<T>& values) {{
    vector<string> out;
    for (const auto& value : values) out.push_back(toJson(value));
    string result = "[";
    for (size_t i = 0; i < out.size(); ++i) {{
        if (i) result += ",";
        result += out[i];
    }}
    result += "]";
    return result;
}}

string toJson(const string& value) {{ return quoteJson(value); }}
string toJson(const char* value) {{ return quoteJson(string(value)); }}
string toJson(bool value) {{ return value ? "true" : "false"; }}
string toJson(int value) {{ return to_string(value); }}
string toJson(long long value) {{ return to_string(value); }}
string toJson(double value) {{ ostringstream ss; ss << value; return ss.str(); }}

string normalizeJson(string value, bool unordered) {{
    value.erase(remove(value.begin(), value.end(), ' '), value.end());
    return value;
}}

void addResult(vector<string>& results, const string& name, const string& input, const string& expected, const string& actual, bool unordered) {{
    bool ok = normalizeJson(expected, unordered) == normalizeJson(actual, unordered);
    results.push_back("{{\\"name\\":" + quoteJson(name) + ",\\"passed\\":" + string(ok ? "true" : "false") + ",\\"input\\":" + input + ",\\"expected\\":" + expected + ",\\"actual\\":" + actual + "}}");
}}

void addError(vector<string>& results, const string& name, const string& input, const string& expected, const string& error) {{
    results.push_back("{{\\"name\\":" + quoteJson(name) + ",\\"passed\\":false,\\"input\\":" + input + ",\\"expected\\":" + expected + ",\\"error\\":" + quoteJson(error) + "}}");
}}

int main() {{
    vector<string> results;
    {''.join(case_blocks)}
    int passed = 0;
    for (const string& item : results) if (item.find("\\"passed\\":true") != string::npos) passed++;
    cout << "{{\\"all_passed\\":" << (passed == (int)results.size() ? "true" : "false") << ",\\"passed\\":" << passed << ",\\"total\\":" << results.size() << ",\\"results\\":[";
    for (size_t i = 0; i < results.size(); ++i) {{
        if (i) cout << ",";
        cout << results[i];
    }}
    cout << "]}}" << endl;
    return 0;
}}
"""

    def _submit(self, *, source_code: str, language: str, timeout_seconds: float) -> Dict[str, Any]:
        payload = {
            "source_code": source_code,
            "language_id": self.language_ids[language],
            "cpu_time_limit": timeout_seconds,
            "wall_time_limit": max(timeout_seconds + 2, 10),
            "memory_limit": 128000,
        }
        return self._post("/submissions?base64_encoded=false&wait=true", payload)

    def _normalize_submission(self, submission: Dict[str, Any], *, language: str, case_count: int) -> Dict[str, Any]:
        status = submission.get("status") or {}
        stdout = (submission.get("stdout") or "").strip()
        stderr = (submission.get("stderr") or "").strip()
        compile_output = (submission.get("compile_output") or "").strip()
        status_id = status.get("id")
        status_description = status.get("description", "Unknown")

        if status_id != 3:
            return {
                "status": self._status_key(status_description),
                "all_passed": False,
                "message": status_description,
                "executor": "judge0",
                "language": language,
                "judge0_status": status,
                "stdout": stdout,
                "stderr": stderr,
                "compile_output": compile_output,
                "results": [],
            }

        try:
            parsed = json.loads(stdout.splitlines()[-1] if stdout else "{}")
        except json.JSONDecodeError:
            parsed = {
                "all_passed": False,
                "passed": 0,
                "total": case_count,
                "results": [],
                "raw_stdout": stdout,
            }

        all_passed = bool(parsed.get("all_passed"))
        passed = int(parsed.get("passed") or 0)
        total = int(parsed.get("total") or case_count)
        return {
            "status": "passed" if all_passed else "wrong_answer",
            "all_passed": all_passed,
            "message": f"{passed}/{total} test cases passed.",
            "executor": "judge0",
            "language": language,
            "judge0_status": status,
            "time": submission.get("time"),
            "memory": submission.get("memory"),
            "stdout": stdout,
            "stderr": stderr,
            "compile_output": compile_output,
            "passed": passed,
            "total": total,
            "results": parsed.get("results", []),
        }

    def _status_key(self, description: str) -> str:
        lowered = (description or "").lower()
        if "compilation" in lowered:
            return "compilation_error"
        if "time" in lowered:
            return "timeout"
        if "runtime" in lowered or "signal" in lowered:
            return "runtime_error"
        return "execution_error"

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Judge0 HTTP {exc.code}: {body}") from exc

    def _get(self, path: str) -> Dict[str, Any]:
        request = urllib.request.Request(f"{self.base_url}{path}", headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))

    def _java_literal(self, value: Any, value_type: Optional[str] = None) -> str:
        if value_type == "linked_list":
            return f"buildListNode({self._java_literal(value, 'int[]')})"
        if value_type == "char[][]":
            rows = value or []
            inner = ", ".join(self._java_literal(row, "char[]") for row in rows)
            return f"new char[][]{{{inner}}}"
        if value_type == "char[]":
            return "new char[]{" + ", ".join(self._java_char_literal(item) for item in (value or [])) + "}"
        if value_type == "int[][]":
            rows = value or []
            inner = ", ".join(self._java_literal(row, "int[]") for row in rows)
            return f"new int[][]{{{inner}}}"
        if value_type == "int[]":
            return "new int[]{" + ", ".join(str(int(item)) for item in (value or [])) + "}"
        if value_type == "string[]":
            return "new String[]{" + ", ".join(json.dumps(str(item)) for item in (value or [])) + "}"
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            return str(value)
        if isinstance(value, str):
            return json.dumps(value)
        if isinstance(value, list):
            if not value:
                return "new int[]{}"
            if all(isinstance(item, list) for item in value):
                inner = ", ".join(self._java_array_literal(item) for item in value)
                return f"new int[][]{{{inner}}}"
            return self._java_array_literal(value)
        return "null"

    def _java_char_literal(self, value: Any) -> str:
        text = str(value or "\0")
        char = text[0] if text else "\0"
        if char == "\\":
            return "'\\\\'"
        if char == "'":
            return "'\\''"
        if char == "\n":
            return "'\\n'"
        if char == "\t":
            return "'\\t'"
        return f"'{char}'"

    def _java_array_literal(self, value: List[Any]) -> str:
        if all(isinstance(item, str) for item in value):
            return "new String[]{" + ", ".join(json.dumps(item) for item in value) + "}"
        if all(isinstance(item, bool) for item in value):
            return "new boolean[]{" + ", ".join("true" if item else "false" for item in value) + "}"
        return "new int[]{" + ", ".join(str(int(item)) for item in value) + "}"

    def _cpp_literal(self, value: Any) -> str:
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            return str(value)
        if isinstance(value, str):
            return json.dumps(value)
        if isinstance(value, list):
            if not value:
                return "vector<int>{}"
            if all(isinstance(item, list) for item in value):
                return "vector<vector<int>>{" + ", ".join(self._cpp_literal(item) for item in value) + "}"
            if all(isinstance(item, str) for item in value):
                return "vector<string>{" + ", ".join(json.dumps(item) for item in value) + "}"
            return "vector<int>{" + ", ".join(str(int(item)) for item in value) + "}"
        return "nullptr"

    def _escape_java(self, value: str) -> str:
        return str(value).replace("\\", "\\\\").replace('"', '\\"')

    def _escape_cpp(self, value: str) -> str:
        return str(value).replace("\\", "\\\\").replace('"', '\\"')


judge0_execution_service = Judge0ExecutionService()
