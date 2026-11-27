"""Deterministic role, evidence, and schedule logic for the local planner slice."""

from __future__ import annotations

from datetime import date
from math import ceil
import re
from typing import Any

from backend.career.planner_schemas import CareerPlanRequest


ANALYSIS_VERSION = "career-planner-v2-evidence"
RUBRIC_VERSION = "career-three-role-rubrics-v1"


ROLE_CATALOG: dict[str, dict[str, Any]] = {
    "backend_developer": {
        "label": "Junior Backend Developer",
        "aliases": ("backend", "backend developer", "backend engineer"),
        "summary": "Build reliable server-side features, APIs, data flows, and tests with a team.",
        "criteria": (
            ("programming", "Programming fundamentals", ("python", "java", "javascript", "typescript", "programming")),
            ("apis", "API design and validation", ("api", "fastapi", "flask", "django", "rest", "backend")),
            ("data", "Data modelling and SQL", ("sql", "postgres", "database", "mysql")),
            ("reliability", "Testing and failure handling", ("test", "testing", "pytest", "error", "validation")),
            ("evidence", "Explain one owned project", ("project", "github", "portfolio", "internship")),
        ),
        "tasks": (
            ("api-foundation", "Foundation", "Turn one project into a usable API", "Expose a focused workflow through a documented endpoint and validate inputs.", "Share a repository or demo with a README and one working endpoint.", "custom", 16, "apis"),
            ("data-model", "Proof of work", "Model and query your data deliberately", "Add a small schema, meaningful constraints, and one query that answers a product question.", "Explain the schema and query trade-offs in your project notes.", "predefined", 10, "data"),
            ("reliability", "Proof of work", "Add tests and failure cases", "Test successful, invalid, and failure paths instead of only the happy path.", "Run a repeatable test suite and describe one failure you handled.", "predefined", 12, "reliability"),
            ("project-story", "Evidence", "Write the project story", "Describe the problem, your contribution, decisions, trade-offs, and result truthfully.", "Add an evidence-led project section to your resume or portfolio.", "resume", 6, "evidence"),
            ("project-defense", "Market test", "Defend your project in an interview", "Practise explaining design choices, testing, and what you would improve next.", "Complete a role-focused mock interview and record the next improvement.", "custom", 4, "programming"),
        ),
    },
    "data_analyst": {
        "label": "Junior Data Analyst",
        "aliases": ("data analyst", "data analytics"),
        "summary": "Turn messy business questions into clear analysis, reliable data work, and useful decisions.",
        "criteria": (
            ("spreadsheets", "Spreadsheet analysis", ("excel", "sheets", "spreadsheet")),
            ("sql", "SQL and data extraction", ("sql", "postgres", "mysql", "database")),
            ("analysis", "Analysis and statistical reasoning", ("analysis", "statistics", "pandas", "python")),
            ("visualisation", "Clear communication of findings", ("dashboard", "visual", "tableau", "power bi", "report")),
            ("evidence", "Portfolio case study", ("project", "github", "portfolio", "internship")),
        ),
        "tasks": (
            ("data-question", "Foundation", "Frame one decision question", "Choose a question with a clear audience, metric, caveat, and expected decision.", "Publish a one-page problem and metric definition.", "resume", 5, "analysis"),
            ("sql-analysis", "Proof of work", "Analyse a realistic dataset", "Use SQL to clean, join, and answer the question with reproducible queries.", "Save the query set and document assumptions.", "predefined", 12, "sql"),
            ("insight-story", "Proof of work", "Make the findings readable", "Create a small dashboard or report with direct labels and limitations.", "Share a decision-focused report with source and caveat notes.", "reports", 10, "visualisation"),
            ("case-study", "Evidence", "Write the analysis case study", "Explain the question, method, findings, limitations, and decision recommendation.", "Add a concise portfolio case study with reproducible artifacts.", "resume", 7, "evidence"),
            ("analysis-defense", "Market test", "Explain the analysis live", "Practise defending your metric, assumptions, and recommendation.", "Complete an analyst-focused mock interview.", "custom", 4, "analysis"),
        ),
    },
    "applied_ml_engineer": {
        "label": "Entry Applied AI / ML Engineer",
        "aliases": ("ml engineer", "machine learning engineer", "ai engineer", "applied ai engineer", "applied ai ml engineer"),
        "summary": "Build, evaluate, and explain practical data or AI systems with reliable engineering foundations.",
        "criteria": (
            ("python", "Python and data handling", ("python", "pandas", "numpy")),
            ("ml", "Model evaluation and problem framing", ("machine learning", "ml", "model", "sklearn", "tensorflow", "pytorch")),
            ("data", "Data and experiment discipline", ("sql", "dataset", "data", "experiment", "version")),
            ("deployment", "Deployable system thinking", ("api", "fastapi", "docker", "deploy", "cloud")),
            ("evidence", "Explainable applied project", ("project", "github", "portfolio", "internship")),
        ),
        "tasks": (
            ("problem-baseline", "Foundation", "Define a measurable ML problem", "Choose a real use case, baseline, metric, data limits, and failure conditions.", "Document the baseline and why the chosen metric fits the decision.", "resume", 8, "ml"),
            ("reproducible-model", "Proof of work", "Build a reproducible model workflow", "Create a repeatable training/evaluation flow with held-out checks and error analysis.", "Share code, data assumptions, metrics, and known limitations.", "predefined", 18, "ml"),
            ("deploy-model", "Proof of work", "Package a small deployed system", "Serve one model capability behind a simple interface and record failure handling.", "Provide a demo/API plus performance and error notes.", "custom", 14, "deployment"),
            ("ml-evidence", "Evidence", "Write the engineering story", "Explain the data, evaluation, trade-offs, tooling, and your individual contribution.", "Create a truthful portfolio entry with a reproducible artifact.", "resume", 7, "evidence"),
            ("ml-defense", "Market test", "Defend the decisions", "Practise model, metric, error, and deployment trade-offs under questioning.", "Complete an applied-AI mock interview with a recorded improvement.", "custom", 5, "python"),
        ),
    },
}


def _clean(value: object) -> str:
    return str(value or "").strip()


def profile_text(profile: dict[str, Any], request: CareerPlanRequest) -> str:
    evidence_text = " ".join(f"{item.title} {item.details}" for item in request.evidence)
    return " ".join([
        _clean(profile.get("skills")),
        _clean(profile.get("experience")),
        " ".join(request.interests),
        evidence_text,
    ]).lower()


def _role_name(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value.lower())).strip()


def resolve_role(request: CareerPlanRequest, profile: dict[str, Any]) -> tuple[str, list[str]]:
    """Resolve an explicit supported role; never infer one from stray keywords."""
    requested = _role_name(request.target_role)
    if not requested:
        raise ValueError("Choose one supported role to build a roadmap. Exploration across roles is not assessed yet.")
    matches = []
    for key, role in ROLE_CATALOG.items():
        names = {_role_name(role["label"]), _role_name(key), *(_role_name(alias) for alias in role["aliases"])}
        if requested in names:
            matches.append(key)
    if len(matches) != 1:
        supported = ", ".join(role["label"] for role in ROLE_CATALOG.values())
        raise ValueError(f"'{request.target_role}' is not a supported role yet. Choose: {supported}.")
    selected = matches[0]
    return selected, [key for key in ROLE_CATALOG if key != selected]


def normalize_salary(request: CareerPlanRequest) -> dict[str, Any]:
    if request.desired_salary_amount is None:
        return {"entered": False, "comparison_status": "not_requested", "message": "No salary goal was entered."}
    if request.salary_basis == "take_home":
        return {
            "entered": True,
            "amount": request.desired_salary_amount,
            "frequency": request.salary_frequency,
            "basis": request.salary_basis,
            "comparison_status": "not_comparable",
            "message": "Take-home pay cannot be compared to CTC or gross listings without tax and deduction assumptions.",
        }
    if request.salary_basis == "stipend":
        return {
            "entered": True,
            "amount": request.desired_salary_amount,
            "frequency": request.salary_frequency,
            "basis": "stipend",
            "comparison_status": "waiting_for_comparable_stipends",
            "message": "Internship stipends are not annual CTC. A comparable stipend cohort has not been reviewed yet.",
        }
    annual = request.desired_salary_amount * (12 if request.salary_frequency == "monthly" else 1)
    return {
        "entered": True,
        "amount": request.desired_salary_amount,
        "frequency": request.salary_frequency,
        "basis": request.salary_basis,
        "annualized_amount": annual,
        "comparison_status": "waiting_for_market_data",
        "message": "A permitted live market provider is not connected, so this target has not been compared with current listings.",
    }


def assess_criteria(
    role_key: str,
    profile: dict[str, Any],
    request: CareerPlanRequest,
    observed_signals: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    profile_claims = " ".join([_clean(profile.get("skills")), _clean(profile.get("experience"))]).lower()
    supplied_claims = " ".join(f"{item.title} {item.details}".lower() for item in request.evidence)
    observed_signals = observed_signals or []
    findings: list[dict[str, Any]] = []
    for key, label, tokens in ROLE_CATALOG[role_key]["criteria"]:
        related = [
            signal for signal in observed_signals
            if key in signal.get("criterion_keys", []) and signal.get("role_key") in (None, role_key)
        ]
        matched = [token for token in tokens if token in f"{profile_claims} {supplied_claims}"]
        if related:
            state = "indicated"
            reason = f"Related platform activity: {related[0]['label']}. {related[0]['detail']}"
        elif matched:
            state = "self_reported"
            reason = f"Your profile or supplied evidence mentions {', '.join(matched[:3])}; this has not been assessed."
        else:
            state = "not_assessed"
            reason = "No assessed role-specific evidence is available yet."
        findings.append({
            "key": key,
            "label": label,
            "importance": "required" if key != "evidence" else "important",
            "state": state,
            "reason": reason,
            "source_ids": [signal["id"] for signal in related],
        })
    return findings


def build_schedule(role_key: str, findings: list[dict[str, Any]], request: CareerPlanRequest, today: date | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    today = today or date.today()
    days_remaining = max(1, (request.target_date - today).days)
    weeks_remaining = max(1, ceil(days_remaining / 7))
    effective_capacity = round(weeks_remaining * request.weekly_hours * 0.8, 1)
    state_by_key = {item["key"]: item["state"] for item in findings}
    milestones: list[dict[str, Any]] = []
    accumulated_hours = 0.0
    for key, phase, title, description, completion_condition, action_route, effort_hours, criterion_key in ROLE_CATALOG[role_key]["tasks"]:
        current_state = state_by_key.get(criterion_key, "not_assessed")
        adjusted_hours = effort_hours
        if current_state == "demonstrated":
            adjusted_hours = max(2.0, round(effort_hours * 0.4, 1))
            description = f"Review your existing evidence, close any gaps, and then {description[:1].lower() + description[1:]}"
        elif current_state in {"indicated", "self_reported"}:
            adjusted_hours = max(3.0, round(effort_hours * 0.7, 1))
            description = f"Validate the claimed skill through a small deliverable. {description}"
        planned_week = max(1, min(weeks_remaining, 1 + int(accumulated_hours / max(1, request.weekly_hours * 0.8))))
        accumulated_hours += adjusted_hours
        milestones.append({
            "key": key,
            "phase": phase,
            "title": title,
            "description": description,
            "completion_condition": completion_condition,
            "action_route": action_route,
            "effort_hours": adjusted_hours,
            "planned_week": planned_week,
            "status": "not_started",
        })
    if accumulated_hours <= effective_capacity * 0.75:
        band, summary = "fits_with_buffer", "The base preparation path fits your stated time with room for setbacks."
    elif accumulated_hours <= effective_capacity:
        band, summary = "fits_with_adjustments", "The base path fits, but the schedule has little room for missed weeks or larger project work."
    elif accumulated_hours <= effective_capacity * 1.3:
        band, summary = "stretch", "The path is possible only if work stays close to the lower effort estimate or the scope changes."
    else:
        band, summary = "does_not_fit", "The stated work does not fit the available preparation capacity before the target date."
    return milestones, {
        "weeks_remaining": weeks_remaining,
        "declared_hours_per_week": request.weekly_hours,
        "planning_buffer_percent": 20,
        "effective_capacity_hours": effective_capacity,
        "planned_effort_hours": round(accumulated_hours, 1),
        "preparation_band": band,
        "summary": summary,
    }


def build_plan_payload(
    profile: dict[str, Any],
    request: CareerPlanRequest,
    today: date | None = None,
    observed_signals: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if request.target_date <= (today or date.today()):
        raise ValueError("Choose a target date in the future")
    role_key, alternative_keys = resolve_role(request, profile)
    role = ROLE_CATALOG[role_key]
    findings = assess_criteria(role_key, profile, request, observed_signals)
    milestones, capacity = build_schedule(role_key, findings, request, today)
    demonstrated = sum(item["state"] == "demonstrated" for item in findings)
    indicated = sum(item["state"] == "indicated" for item in findings)
    self_reported = sum(item["state"] == "self_reported" for item in findings)
    unassessed = sum(item["state"] == "not_assessed" for item in findings)
    confidence = "medium" if demonstrated >= 2 else "low"
    next_milestone = milestones[0] if milestones else None
    alternatives = [{
        "role_key": key,
        "label": ROLE_CATALOG[key]["label"],
        "reason": "This is an adjacent supported track. Compare it after you complete a short evidence task or change your priorities.",
    } for key in alternative_keys]
    return {
        "analysis_version": ANALYSIS_VERSION,
        "goal": {
            "mode": request.goal_mode,
            "requested_role": request.target_role or None,
            "selected_role_key": role_key,
            "selected_role_label": role["label"],
            "target_date": request.target_date.isoformat(),
            "location": request.location or "Location not selected",
            "work_preference": request.work_preference,
            "employment_type": request.employment_type,
            "hiring_channel": request.hiring_channel,
        },
        "role_reality": {"summary": role["summary"], "track_status": "prototype rubric; domain review pending"},
        "preparation": capacity,
        "confidence": {
            "level": confidence,
            "reason": "This reflects evidence coverage, not hiring probability. Platform activity and self-reports still need role-specific assessment.",
        },
        "salary": normalize_salary(request),
        "market": {
            "state": "not_connected",
            "title": "Current job-market data is not connected yet",
            "message": "This local prototype uses a reviewed role rubric. It does not claim current vacancy counts, competition, or salary ranges until a permitted provider passes coverage and licence evaluation.",
            "last_updated": None,
        },
        "criteria": findings,
        "observed_evidence": observed_signals or [],
        "evidence_summary": {"demonstrated": demonstrated, "indicated": indicated, "self_reported": self_reported, "not_assessed": unassessed},
        "milestones": milestones,
        "next_action": next_milestone,
        "alternatives": alternatives,
        "assumptions": [
            f"You can sustain {request.weekly_hours} hours per week with a 20% planning buffer.",
            "Milestone estimates are planning estimates and will be calibrated from completion data.",
            "Current job-market and salary claims are withheld until a permitted source is connected.",
            "Your preferred hiring channel is recorded, but no verified campus or programme calendar is connected yet.",
        ],
        "sources": [
            {"type": "role_rubric", "label": f"{role['label']} {RUBRIC_VERSION}", "state": "prototype; domain review pending"},
            {"type": "student_evidence", "label": "First-party Career activity", "state": "criterion-scoped signals"},
            {"type": "market", "label": "Live market provider", "state": "not connected"},
        ],
    }
