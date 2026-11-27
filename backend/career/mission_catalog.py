"""Curated, comparable Career Mission definitions.

Each mission is a stable assessment contract, not an LLM-generated assignment:
people completing the same brief should be able to compare the proof they
created.  The library intentionally offers two cadences: a focused weekly
delivery and a deeper biweekly build.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any


def _mission(
    *,
    key: str,
    track: str,
    title: str,
    competency: str,
    cadence: str,
    mission_type: str,
    mission_type_label: str,
    summary: str,
    instructions: list[str],
    required_paths: list[str],
    minimum_declared_files: int,
    required_checks: list[str],
) -> dict[str, Any]:
    return {
        "key": key,
        "track": track,
        "title": title,
        "competency": competency,
        "cadence": cadence,
        "mission_type": mission_type,
        "mission_type_label": mission_type_label,
        "duration_days": 7 if cadence == "weekly" else 14,
        "summary": summary,
        "instructions": instructions,
        "contract": {
            "required_artifacts": ["public GitHub repository", "pinned commit", "deployment or report link", "demo video"],
            "required_paths": required_paths,
            "minimum_declared_files": minimum_declared_files,
            "required_checks": required_checks,
        },
    }


MISSION_CATALOG: dict[str, dict[str, Any]] = {
    "backend-api-sprint": _mission(
        key="backend-api-sprint", track="backend_developer", title="Ship a small production-minded API",
        competency="API design, validation, and reliability", cadence="weekly", mission_type="api_build", mission_type_label="Build an API",
        summary="Turn one narrow product workflow into a deployed API with validation, tests, and a useful failure response.",
        instructions=[
            "Choose one workflow. For example, build a campus lab-booking API that lets students reserve a slot and handles competing requests.",
            "Implement at least one create/read/update flow with clear request validation and useful errors.",
            "Add a health endpoint plus tests for a success path and an invalid input path.",
            "Deploy the API or a small client that demonstrates it, then record a concise walkthrough.",
        ],
        required_paths=["README.md", "app/main.py", "tests/test_health.py"], minimum_declared_files=5,
        required_checks=["health endpoint", "input validation", "automated test", "deployment evidence"],
    ),
    "backend-reliability-sprint": _mission(
        key="backend-reliability-sprint", track="backend_developer", title="Debug a failing service",
        competency="Debugging, testing, and failure handling", cadence="weekly", mission_type="debugging", mission_type_label="Debug code",
        summary="Trace a real failure in a small API or service, fix it safely, and prove the failure cannot silently return.",
        instructions=[
            "Start with a deliberately failing or unreliable service you own; explain the observable symptom first.",
            "Locate the root cause, add a safe error boundary, and preserve a clear user-facing response.",
            "Write tests for the happy path, invalid input, and the original failure path.",
            "Document the diagnosis, the fix, and one trade-off in the README and walkthrough.",
        ],
        required_paths=["README.md", "tests/test_success.py", "tests/test_failure.py"], minimum_declared_files=6,
        required_checks=["reproduction note", "success test", "failure-path test", "root-cause explanation"],
    ),
    "backend-workflow-clone": _mission(
        key="backend-workflow-clone", track="backend_developer", title="Clone a practical backend workflow",
        competency="System design and product workflow delivery", cadence="biweekly", mission_type="project_clone", mission_type_label="Clone a project",
        summary="Rebuild the backend of a useful product workflow—such as a job tracker or booking flow—with a clear domain model and usable API.",
        instructions=[
            "Pick a recognisable workflow and define the users, entities, lifecycle states, and one permission rule.",
            "Build the core API routes, validation, persistence layer, and at least one filtered or paginated view.",
            "Add tests for the core lifecycle and one destructive or invalid action.",
            "Deploy a working demo or client and explain the architecture in the README and video.",
        ],
        required_paths=["README.md", "app/main.py", "app/routes/applications.py", "tests/test_workflow.py"], minimum_declared_files=8,
        required_checks=["domain workflow", "persistence", "permission or validation rule", "lifecycle tests"],
    ),
    "backend-integration-sprint": _mission(
        key="backend-integration-sprint", track="backend_developer", title="Ship a resilient external API integration",
        competency="Integration design and operational reliability", cadence="biweekly", mission_type="api_integration", mission_type_label="Integrate an API",
        summary="Build an integration around a third-party API or webhook with retries, validation, observability, and a demoable workflow.",
        instructions=[
            "Choose a safe public API or webhook scenario and define what happens when it is unavailable or invalid.",
            "Build an integration boundary with validation, timeouts or retries, and structured error handling.",
            "Test a normal response, malformed response, and unavailable dependency path.",
            "Show the complete flow in a deployed demo and document operational assumptions.",
        ],
        required_paths=["README.md", "app/integrations/provider.py", "tests/test_integration.py"], minimum_declared_files=8,
        required_checks=["integration boundary", "failure handling", "integration test", "operational note"],
    ),
    "frontend-product-clone": _mission(
        key="frontend-product-clone", track="frontend_developer", title="Rebuild a focused product flow",
        competency="Frontend implementation and product polish", cadence="weekly", mission_type="project_clone", mission_type_label="Clone a project",
        summary="Recreate one useful product flow—not a static screenshot—with responsive, usable states and a deployed demo.",
        instructions=[
            "Choose one flow such as onboarding, a dashboard, a job board, or a checkout-like form.",
            "Implement loading, empty, and error or validation states rather than only the happy screen.",
            "Make the page usable at a narrow mobile width and document accessibility decisions.",
            "Deploy it and record a 60–90 second walkthrough of the interaction.",
        ],
        required_paths=["README.md", "src/App.tsx", "src/main.tsx"], minimum_declared_files=5,
        required_checks=["responsive flow", "empty or loading state", "validation or error state", "deployment evidence"],
    ),
    "frontend-debug-sprint": _mission(
        key="frontend-debug-sprint", track="frontend_developer", title="Debug a broken product flow",
        competency="Browser debugging and interface reliability", cadence="weekly", mission_type="debugging", mission_type_label="Debug code",
        summary="Take a visibly broken interface, identify the source of failure, repair it, and show tests or reproducible checks.",
        instructions=[
            "Choose a small broken flow with an observable bug in state, rendering, form handling, accessibility, or responsiveness.",
            "Record the reproduction steps and use browser or component-level evidence to isolate the issue.",
            "Implement the fix without regressing the working path, then add a focused test or repeatable check.",
            "Document the diagnosis and show before/after behaviour in the walkthrough.",
        ],
        required_paths=["README.md", "src/App.tsx", "src/__tests__/flow.test.tsx"], minimum_declared_files=5,
        required_checks=["reproduction steps", "root-cause note", "focused regression check", "before-after demo"],
    ),
    "frontend-api-workbench": _mission(
        key="frontend-api-workbench", track="frontend_developer", title="Build an API-connected dashboard",
        competency="Frontend data flow and product states", cadence="biweekly", mission_type="api_build", mission_type_label="Build with an API",
        summary="Create a working dashboard backed by a public or self-built API, with clear loading, error, and empty states.",
        instructions=[
            "Choose a product question the user can answer using live or mock API data.",
            "Build the data layer, loading and retry behaviour, empty state, and a useful failure message.",
            "Add filtering, a detail view, or another meaningful interaction beyond displaying a list.",
            "Deploy the project and explain the API boundary and UX choices in the README and video.",
        ],
        required_paths=["README.md", "src/App.tsx", "src/api/client.ts", "src/components/Dashboard.tsx"], minimum_declared_files=8,
        required_checks=["API data flow", "loading state", "error state", "meaningful interaction"],
    ),
    "frontend-product-clone-extended": _mission(
        key="frontend-product-clone-extended", track="frontend_developer", title="Clone and improve a multi-step product journey",
        competency="Product architecture and interaction quality", cadence="biweekly", mission_type="project_clone", mission_type_label="Clone a project",
        summary="Rebuild a multi-step product experience and improve one notable usability or accessibility weakness you find.",
        instructions=[
            "Choose a real product journey with at least three connected states or screens.",
            "Rebuild the experience with responsive behaviour, form validation, and preserved state between steps.",
            "Identify one UX or accessibility improvement and implement it deliberately rather than copying blindly.",
            "Publish the build and use the walkthrough to compare the original intent with your implementation.",
        ],
        required_paths=["README.md", "src/App.tsx", "src/components/StepForm.tsx", "src/pages/Flow.tsx"], minimum_declared_files=9,
        required_checks=["multi-step journey", "responsive design", "state preservation", "intentional improvement"],
    ),
    "data-decision-brief": _mission(
        key="data-decision-brief", track="data_analyst", title="Answer a decision with reproducible data work",
        competency="SQL analysis and evidence communication", cadence="weekly", mission_type="data_analysis", mission_type_label="Analyse data",
        summary="Use a realistic dataset to answer one decision question with transparent assumptions and a readable conclusion.",
        instructions=[
            "State the audience, decision, metric, source, and known limitation before analysing data.",
            "Create reproducible SQL or notebook work that cleans and answers the question.",
            "Present direct labels and a written recommendation; do not hide the conclusion behind a chart.",
            "Record a walkthrough that explains one caveat or assumption honestly.",
        ],
        required_paths=["README.md", "analysis.sql", "data_dictionary.md"], minimum_declared_files=4,
        required_checks=["decision question", "reproducible query", "source caveat", "written recommendation"],
    ),
    "data-pipeline-debug": _mission(
        key="data-pipeline-debug", track="data_analyst", title="Debug a misleading data pipeline",
        competency="Data quality and analytical debugging", cadence="weekly", mission_type="debugging", mission_type_label="Debug code",
        summary="Find and repair a data transformation or query that produces an incorrect business conclusion.",
        instructions=[
            "Start with a reproducible bad output caused by a join, missing values, date logic, duplicate rows, or a metric definition.",
            "Show the faulty result, isolate the cause, and explain the impact of the mistake.",
            "Fix the pipeline or query and add a data-quality check that would catch the regression.",
            "Document the before/after recommendation in a concise report or walkthrough.",
        ],
        required_paths=["README.md", "analysis.sql", "tests/test_data_quality.py"], minimum_declared_files=5,
        required_checks=["reproducible bad output", "root-cause explanation", "data-quality check", "corrected conclusion"],
    ),
    "data-dashboard-clone": _mission(
        key="data-dashboard-clone", track="data_analyst", title="Clone a decision dashboard with a real data model",
        competency="Dashboard design and analytical product thinking", cadence="biweekly", mission_type="project_clone", mission_type_label="Clone a project",
        summary="Rebuild a useful decision dashboard from a real product domain and justify the data model, metrics, and caveats.",
        instructions=[
            "Choose a decision dashboard concept such as hiring funnel, ecommerce retention, support operations, or cohort health.",
            "Model the data, define the metrics, and build reproducible transformations for every visible number.",
            "Design the dashboard to answer a decision, with direct labels and an honest limitation or caveat.",
            "Publish the dashboard or report and walk through one decision it changes.",
        ],
        required_paths=["README.md", "analysis.sql", "data_dictionary.md", "dashboard/dashboard.md"], minimum_declared_files=8,
        required_checks=["data model", "metric definitions", "decision-focused dashboard", "documented caveat"],
    ),
    "data-metric-api": _mission(
        key="data-metric-api", track="data_analyst", title="Build a small metrics API",
        competency="Analytics engineering and API delivery", cadence="biweekly", mission_type="api_build", mission_type_label="Build an API",
        summary="Expose a small, documented metrics API that turns clean data into decision-ready output.",
        instructions=[
            "Choose one business entity and define the metric contract an application could consume.",
            "Create transformations or queries that produce stable metric outputs with validation.",
            "Expose at least two documented endpoints or query modes, plus one failure response.",
            "Deploy the API or a report client and explain lineage, freshness, and limitations.",
        ],
        required_paths=["README.md", "app/main.py", "analysis.sql", "tests/test_metrics.py"], minimum_declared_files=8,
        required_checks=["metric contract", "validated query", "documented endpoint", "failure response"],
    ),
    "ml-evaluation-demo": _mission(
        key="ml-evaluation-demo", track="applied_ml_engineer", title="Build an evaluated ML demo",
        competency="Problem framing, evaluation, and deployment", cadence="weekly", mission_type="model_demo", mission_type_label="Build a model demo",
        summary="Create a small model-backed experience with a baseline, an explicit metric, and an honest explanation of limits.",
        instructions=[
            "Frame a bounded prediction or classification problem with a clear user and decision.",
            "Train or use a small reproducible baseline and record its metric and limitations.",
            "Expose a simple inference experience through an API or interactive demo.",
            "Use the walkthrough to show one failure case and how you would improve it.",
        ],
        required_paths=["README.md", "src/train.py", "src/evaluate.py"], minimum_declared_files=6,
        required_checks=["baseline metric", "evaluation script", "demo or API", "documented limitation"],
    ),
    "ml-inference-api": _mission(
        key="ml-inference-api", track="applied_ml_engineer", title="Ship a small inference API",
        competency="Model serving, validation, and observability", cadence="weekly", mission_type="api_build", mission_type_label="Build an API",
        summary="Wrap a small model or deterministic classifier in a documented API with safe inputs, outputs, and failure handling.",
        instructions=[
            "Define a narrow input/output contract and the user decision the prediction supports.",
            "Build the inference route with validation, model-loading behaviour, and one safe failure case.",
            "Add tests for a valid request, invalid request, and a deterministic expected output.",
            "Deploy a demo client or API and document inference limitations and monitoring needs.",
        ],
        required_paths=["README.md", "app/main.py", "app/model.py", "tests/test_inference.py"], minimum_declared_files=6,
        required_checks=["input contract", "inference endpoint", "automated test", "model limitation"],
    ),
    "ml-evaluation-debug": _mission(
        key="ml-evaluation-debug", track="applied_ml_engineer", title="Debug a misleading model evaluation",
        competency="ML debugging and evaluation integrity", cadence="weekly", mission_type="debugging", mission_type_label="Debug code",
        summary="Investigate a model result that looks convincing but is flawed because of leakage, split logic, labels, or metric choice.",
        instructions=[
            "Create or choose a reproducible evaluation problem with a misleading baseline result.",
            "Identify the source of the bad signal and explain why a user or team could make the wrong decision.",
            "Correct the pipeline, split, labels, or metric and compare the before/after result honestly.",
            "Add a guardrail test or documented check that would catch the issue next time.",
        ],
        required_paths=["README.md", "src/evaluate.py", "tests/test_evaluation.py"], minimum_declared_files=6,
        required_checks=["misleading result", "root-cause explanation", "corrected evaluation", "regression guardrail"],
    ),
    "ml-product-clone": _mission(
        key="ml-product-clone", track="applied_ml_engineer", title="Clone a useful AI product flow",
        competency="AI product design and end-to-end delivery", cadence="biweekly", mission_type="project_clone", mission_type_label="Clone a project",
        summary="Rebuild a focused AI-enabled product flow with transparent inputs, outputs, error states, and a responsible product explanation.",
        instructions=[
            "Choose one practical AI interaction such as document triage, interview feedback, support classification, or content tagging.",
            "Build the complete flow from user input through result presentation, including loading, empty, and failure states.",
            "Show how users can inspect or correct the result rather than treating model output as unquestionable.",
            "Deploy the product and document the model, data, cost, privacy, and quality trade-offs.",
        ],
        required_paths=["README.md", "src/App.tsx", "app/main.py", "tests/test_flow.py"], minimum_declared_files=10,
        required_checks=["end-to-end user flow", "inspectable result", "failure state", "responsible-use note"],
    ),
    "ml-delivery-sprint": _mission(
        key="ml-delivery-sprint", track="applied_ml_engineer", title="Deliver an end-to-end ML feature",
        competency="ML systems thinking and product delivery", cadence="biweekly", mission_type="end_to_end_build", mission_type_label="Ship an end-to-end feature",
        summary="Plan, build, evaluate, and deploy a contained ML feature with clear product criteria and a realistic operating model.",
        instructions=[
            "Define the user, decision, success criterion, fallback behaviour, and data or model boundary.",
            "Build a reproducible data or prompt pipeline, evaluation, API or UI, and explicit error handling.",
            "Demonstrate a normal result, an edge case, and the safe fallback behaviour.",
            "Write a concise delivery brief covering quality, latency, cost, privacy, and next experiment.",
        ],
        required_paths=["README.md", "src/evaluate.py", "app/main.py", "tests/test_feature.py"], minimum_declared_files=10,
        required_checks=["product criterion", "evaluation", "deployed feature", "operating trade-off"],
    ),
}


TRACK_LABELS = {
    "backend_developer": "Backend",
    "frontend_developer": "Frontend",
    "data_analyst": "Data analysis",
    "applied_ml_engineer": "Applied AI / ML",
}


def normalize_track(role_key: str | None) -> str:
    """Map planner role keys and profile terms to a small initial catalog."""
    value = str(role_key or "").strip().lower()
    if value in {"frontend", "frontend_developer", "ui_developer", "react_developer"}:
        return "frontend_developer"
    if value in {"data", "data_analyst", "business_analyst"}:
        return "data_analyst"
    if value in {"ml", "ai", "applied_ml_engineer", "ml_engineer", "ai_engineer"}:
        return "applied_ml_engineer"
    return "backend_developer"


def mission_templates_for_track(track: str | None) -> list[dict[str, Any]]:
    normalized = normalize_track(track)
    rows = [deepcopy(item) for item in MISSION_CATALOG.values() if item["track"] == normalized]
    return sorted(rows, key=lambda item: (item["duration_days"], item["mission_type_label"], item["title"]))


def mission_template(mission_key: str) -> dict[str, Any] | None:
    item = MISSION_CATALOG.get(str(mission_key or "").strip())
    return deepcopy(item) if item else None
