"""Versioned, closed pilot curriculum for the first evidence-led roadmap loop.

This is deliberately small and marked as a pilot. Domain-review approval is a
separate operational step; importing this module does not assert that happened.
"""

from __future__ import annotations

from typing import Any


PACK_VERSION = "python-backend-pilot-v1"
PACK_ROLE = "backend_developer"
PACK_REVIEW_STATUS = "pilot_content_review_pending"

RESOURCES: dict[str, dict[str, Any]] = {
    "python-control-flow": {
        "title": "Python: More Control Flow Tools", "provider": "Python documentation",
        "url": "https://docs.python.org/3/tutorial/controlflow.html", "minutes": 45,
    },
    "http-overview": {
        "title": "Overview of HTTP", "provider": "MDN Web Docs",
        "url": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Overview", "minutes": 35,
    },
    "fastapi-first-steps": {
        "title": "FastAPI: First Steps", "provider": "FastAPI documentation",
        "url": "https://fastapi.tiangolo.com/tutorial/first-steps/", "minutes": 40,
    },
    "fastapi-request-body": {
        "title": "FastAPI: Request Body", "provider": "FastAPI documentation",
        "url": "https://fastapi.tiangolo.com/tutorial/body/", "minutes": 40,
    },
    "fastapi-errors": {
        "title": "FastAPI: Handling Errors", "provider": "FastAPI documentation",
        "url": "https://fastapi.tiangolo.com/tutorial/handling-errors/", "minutes": 35,
    },
    "pytest-assertions": {
        "title": "pytest: Assertions in Tests", "provider": "pytest documentation",
        "url": "https://docs.pytest.org/en/stable/how-to/assert.html", "minutes": 35,
    },
    "postgres-sql": {
        "title": "PostgreSQL: The SQL Language", "provider": "PostgreSQL documentation",
        "url": "https://www.postgresql.org/docs/current/tutorial-sql.html", "minutes": 50,
    },
}


COMPETENCIES: dict[str, dict[str, Any]] = {
    "python_functions": {"label": "Python functions and data flow", "prerequisites": (), "resource_ids": ("python-control-flow",)},
    "http_contracts": {"label": "HTTP requests and responses", "prerequisites": ("python_functions",), "resource_ids": ("http-overview",)},
    "api_routes": {"label": "FastAPI route construction", "prerequisites": ("http_contracts",), "resource_ids": ("fastapi-first-steps",)},
    "input_validation": {"label": "Request validation", "prerequisites": ("api_routes",), "resource_ids": ("fastapi-request-body",)},
    "api_testing": {"label": "Success and failure-path tests", "prerequisites": ("api_routes",), "resource_ids": ("pytest-assertions",)},
    "error_handling": {"label": "Useful API failure responses", "prerequisites": ("input_validation", "api_testing"), "resource_ids": ("fastapi-errors",)},
    "sql_modelling": {"label": "Data modelling and SQL", "prerequisites": ("python_functions",), "resource_ids": ("postgres-sql",)},
    "project_explanation": {"label": "Explain an owned backend project", "prerequisites": ("api_routes", "api_testing"), "resource_ids": ("fastapi-first-steps",)},
}


TASKS: dict[str, dict[str, Any]] = {
    "python_functions": {
        "title": "Make one Python workflow reliable", "estimated_hours": 4,
        "instructions": "In a small task tracker, implement normalize_task(title, priority): trim the title, reject an empty title or unknown priority, and return a predictable task record. Add examples for valid input and two invalid inputs. If you have an accessible project, use an equivalent input workflow there.",
        "fallback": "Implement normalize_task with a trimmed non-empty title and one explicit rejection for an empty title.",
        "extension": "Add two boundary cases and refactor duplicate logic.",
        "checks": ("A runnable function is present", "An invalid case is handled", "The result is explained"),
        "fallback_checks": ("A runnable function is present", "An invalid case is handled"),
        "verification_question": "Which input breaks the first version of your function, and how does your final version handle it?",
    },
    "http_contracts": {
        "title": "Define an HTTP contract for a real action", "estimated_hours": 4,
        "instructions": "Specify and implement POST /tasks for a task tracker (or the equivalent action in your project). Show a sample request, a 201 success response and a clear invalid-input response. Explain which behavior a client can rely on.",
        "fallback": "Specify POST /tasks with its request body, one success response and one invalid-input response; implementation can follow next week.",
        "extension": "Document a second failure case and why its status code differs.",
        "checks": ("Method and path are clear", "Success response is concrete", "Invalid response is concrete"),
        "fallback_checks": ("Method and path are clear", "Success response is concrete", "Invalid response is concrete"),
        "verification_question": "Why did you choose that status code for the invalid request?",
    },
    "api_routes": {
        "title": "Build one useful FastAPI endpoint", "estimated_hours": 5,
        "instructions": "Implement GET /tasks/{task_id} for a small task tracker (or an equivalent read endpoint in your project). Return a task record for a known ID, a useful not-found response for an unknown ID, and document reproducible request/response examples.",
        "fallback": "Create GET /tasks/{task_id} with one known task and document the successful response.",
        "extension": "Add a second route that reuses the same domain model.",
        "checks": ("Endpoint is present", "Request and response example exists", "Behavior can be reproduced"),
        "fallback_checks": ("Endpoint is present", "Request and response example exists"),
        "verification_question": "What changes when the endpoint receives a value it did not expect?",
    },
    "input_validation": {
        "title": "Validate an API input and show its failure", "estimated_hours": 5,
        "instructions": "Add a typed request model to POST /tasks (or your equivalent endpoint): require a non-blank title and constrain priority to a small named set. Demonstrate one valid request and two invalid requests, including their response codes.",
        "fallback": "Add a non-blank title rule to POST /tasks and demonstrate one accepted and one rejected request.",
        "extension": "Add a domain rule that cannot be expressed by a basic type alone.",
        "checks": ("Validation rule exists", "Valid input works", "Two invalid inputs are demonstrated"),
        "fallback_checks": ("Validation rule exists", "Valid input works", "One invalid input is demonstrated"),
        "verification_question": "Which invalid input would have passed before your change, and why is it rejected now?",
    },
    "api_testing": {
        "title": "Test the endpoint beyond the happy path", "estimated_hours": 5,
        "instructions": "Add repeatable tests for a successful task request, a blank title, and a missing or unknown task ID (or equivalent cases in your project). Record the exact test command and result; explain what remains untested.",
        "fallback": "Add one success test and one blank-title failure test, with a reproducible run command.",
        "extension": "Add a regression test for a bug you found while testing.",
        "checks": ("Success test is present", "Failure test is present", "Run command and result are recorded"),
        "fallback_checks": ("Success test is present", "Failure test is present"),
        "verification_question": "Which bug could still survive your current tests, and what test would catch it?",
    },
    "error_handling": {
        "title": "Return a safe and useful failure response", "estimated_hours": 5,
        "instructions": "Handle an unknown task ID with a stable client response that does not expose a stack trace or internal storage details. Add a test for that response and explain what should be logged server-side.",
        "fallback": "Handle an unknown task ID with a safe response and explain why the client receives that status.",
        "extension": "Add a second failure mode with a different recovery path.",
        "checks": ("Expected failure is handled", "Internal details are not exposed", "A failure-path test is present"),
        "fallback_checks": ("Expected failure is handled", "Internal details are not exposed"),
        "verification_question": "What information should the client receive, and what should remain in server logs?",
    },
    "sql_modelling": {
        "title": "Model and query a small backend dataset", "estimated_hours": 6,
        "instructions": "Model users and tasks with an ownership relationship and a constraint that rejects invalid task data. Write and run a query answering which open tasks are overdue for one user; explain the result and a limitation.",
        "fallback": "Model a tasks table with a required title, then run a filtered query for open tasks with an overdue date.",
        "extension": "Add a join and explain what would make its result misleading.",
        "checks": ("Entities and relationship are explained", "Constraint has a reason", "Query and result are reproducible"),
        "fallback_checks": ("One entity is explained", "Constraint has a reason", "Filtered query is reproducible"),
        "verification_question": "What incorrect data does your constraint prevent?",
    },
    "project_explanation": {
        "title": "Defend one backend design choice", "estimated_hours": 4,
        "instructions": "Write a concise note for your task-tracker API (or your own accessible backend project): the user problem, your specific contribution, one design trade-off, linked evidence of behavior, and one known limitation. Be ready to answer a maintainer's follow-up.",
        "fallback": "Explain the problem, your own contribution and one limitation with a link to the work.",
        "extension": "Record a short walkthrough and answer a follow-up about a failure case.",
        "checks": ("Contribution is specific", "One trade-off is explained", "Evidence and limitation are linked"),
        "fallback_checks": ("Contribution is specific", "One limitation is explained", "Work is linked"),
        "verification_question": "What would you change first if another developer needed to maintain this project?",
    },
}


DIAGNOSTIC_QUESTIONS: tuple[dict[str, Any], ...] = (
    {"id": "python-1", "competency": "python_functions", "prompt": "What is the safest first action when a function receives a required value in the wrong type?", "options": (("a", "Ignore it"), ("b", "Validate or reject it explicitly"), ("c", "Log it and keep going")), "answer": "b"},
    {"id": "http-1", "competency": "http_contracts", "prompt": "Which HTTP method is normally used to retrieve a resource without changing it?", "options": (("a", "GET"), ("b", "POST"), ("c", "PATCH")), "answer": "a"},
    {"id": "api-1", "competency": "api_routes", "prompt": "What should an API endpoint document for a client?", "options": (("a", "Only its internal function name"), ("b", "Only its deployment server"), ("c", "Its request and response contract")), "answer": "c"},
    {"id": "validation-1", "competency": "input_validation", "prompt": "What should a typed request model do with malformed input?", "options": (("a", "Reject it with a clear validation response"), ("b", "Silently replace it"), ("c", "Save it before checking")), "answer": "a"},
    {"id": "testing-1", "competency": "api_testing", "prompt": "Which test is most useful alongside a successful request test?", "options": (("a", "The same successful request twice"), ("b", "An invalid or boundary input case"), ("c", "A screenshot only")), "answer": "b"},
    {"id": "sql-1", "competency": "sql_modelling", "prompt": "Why add a database constraint?", "options": (("a", "To reject invalid data consistently"), ("b", "To make all queries faster"), ("c", "To avoid defining entities")), "answer": "a"},
)


def diagnostic_public_questions() -> list[dict[str, Any]]:
    return [
        {"id": question["id"], "competency": question["competency"], "prompt": question["prompt"],
         "options": [{"id": key, "label": label} for key, label in question["options"]]}
        for question in DIAGNOSTIC_QUESTIONS
    ]


def validate_catalog() -> None:
    """Fail closed on broken prerequisites, cycles, resources, or task contracts."""
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(key: str) -> None:
        if key in visiting:
            raise ValueError(f"Cyclic competency prerequisite at {key}")
        if key in visited:
            return
        if key not in COMPETENCIES or key not in TASKS:
            raise ValueError(f"Missing competency or task: {key}")
        visiting.add(key)
        item = COMPETENCIES[key]
        for parent in item["prerequisites"]:
            visit(parent)
        for resource_id in item["resource_ids"]:
            if resource_id not in RESOURCES:
                raise ValueError(f"Missing approved resource: {resource_id}")
        task = TASKS[key]
        if not task["checks"] or not task["fallback_checks"] or not task["verification_question"] or task["estimated_hours"] <= 0:
            raise ValueError(f"Incomplete task contract: {key}")
        visiting.remove(key)
        visited.add(key)

    for competency_key in COMPETENCIES:
        visit(competency_key)


validate_catalog()
