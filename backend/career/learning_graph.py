"""Short, side-effect-free LangGraph run for a candidate's next week.

The application service alone persists the validated result. No graph checkpoint
or student artifact is held between visits.
"""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from backend.career.learning_catalog import COMPETENCIES, PACK_VERSION, RESOURCES, TASKS, validate_catalog


class LearningState(TypedDict, total=False):
    levels: dict[str, str]
    weekly_hours: int
    project_context: str
    market_claims: list[dict[str, Any]]
    objective_key: str
    reason: str
    task: dict[str, Any]


def _select_objective(state: LearningState) -> LearningState:
    levels = state["levels"]
    skill_links = {
        "python_functions": {"python"}, "http_contracts": {"http", "rest_api"},
        "api_routes": {"fastapi", "rest_api"}, "input_validation": {"fastapi"},
        "api_testing": {"pytest"}, "error_handling": {"http", "rest_api"},
        "sql_modelling": {"sql", "postgresql"}, "project_explanation": set(),
    }
    claims = [claim for claim in state.get("market_claims", []) if claim.get("type") == "skill_share"]
    # An answered diagnostic question is only introductory evidence. The first
    # unassessed eligible gap gets a practical task; introduced-only skills are
    # revisited after unassessed gaps rather than called demonstrated.
    for desired_level in ("stale", "unassessed", "introduced", "practiced", "applied"):
        eligible = [(key, competency) for key, competency in COMPETENCIES.items()
                    if levels.get(key, "unassessed") == desired_level
                    and all(levels.get(parent, "unassessed") == "demonstrated" for parent in competency["prerequisites"])]
        eligible.sort(key=lambda pair: -max(
            (float(claim["payload"].get("share") or 0) for claim in claims
             if claim.get("skill_key") in skill_links[pair[0]]), default=0,
        ))
        for key, competency in eligible:
            if levels.get(key, "unassessed") != desired_level:
                continue
            label = competency["label"]
            source = ("its 90-day review is due and should be reinforced" if desired_level == "stale"
                      else "no assessed practical proof exists yet" if desired_level == "unassessed"
                      else "this skill needs stronger practical proof")
            reason = f"{label} is the next prerequisite-eligible objective because {source}."
            matching = [claim for claim in claims if claim.get("skill_key") in skill_links[key]]
            if matching:
                best = max(matching, key=lambda claim: claim["payload"].get("share") or 0)
                reason += (f" Reviewed {best['skill_key']} appears in {best['payload']['numerator']} of "
                           f"{best['payload']['denominator']} comparable postings in the tracked panel; "
                           "this is a tie-breaker, not a guarantee of hiring.")
            return {"objective_key": key, "reason": reason}
    return {"objective_key": "project_explanation", "reason": "Reinforce your strongest project evidence and explain its limits."}


def _customize_task(state: LearningState) -> LearningState:
    key = state["objective_key"]
    template = TASKS[key]
    competency = COMPETENCIES[key]
    hours = state["weekly_hours"]
    is_fallback = hours < template["estimated_hours"] + 1
    project = state.get("project_context", "").strip()
    context_note = (
        f"You described this project: {project[:350]}. Use it only if you can access it; otherwise use a small task-tracker starter scenario."
        if project else "Use a small task-tracker starter scenario or a project you can access."
    )
    resources = [{"id": resource_id, **RESOURCES[resource_id]} for resource_id in competency["resource_ids"]]
    return {"task": {
        "template_key": key,
        "competency_key": key,
        "title": template["title"],
        "objective": competency["label"],
        "instructions": template["fallback"] if is_fallback else template["instructions"],
        "context_note": context_note,
        "fallback": template["fallback"],
        "extension": template["extension"],
        "checks": list(template["fallback_checks"] if is_fallback else template["checks"]),
        "verification_question": template["verification_question"],
        "estimated_hours": min(hours, template["estimated_hours"]) if is_fallback else template["estimated_hours"],
        "is_fallback": is_fallback,
        "resources": resources,
        "pack_version": PACK_VERSION,
        "assessment_mode": "human_review_required",
    }}


def _validate_task(state: LearningState) -> LearningState:
    validate_catalog()
    key = state["objective_key"]
    task = state["task"]
    if key not in COMPETENCIES or task["template_key"] != key:
        raise ValueError("Unknown weekly task")
    if task["estimated_hours"] > state["weekly_hours"] or task["estimated_hours"] < 1:
        raise ValueError("Weekly task does not fit the student's hours")
    if not task["checks"] or not task["verification_question"]:
        raise ValueError("Weekly task has no assessment contract")
    if any(resource["id"] not in RESOURCES or resource["url"] != RESOURCES[resource["id"]]["url"] for resource in task["resources"]):
        raise ValueError("Weekly task uses an unapproved resource")
    return {}


_builder = StateGraph(LearningState)
_builder.add_node("select_objective", _select_objective)
_builder.add_node("customize_task", _customize_task)
_builder.add_node("validate_task", _validate_task)
_builder.add_edge(START, "select_objective")
_builder.add_edge("select_objective", "customize_task")
_builder.add_edge("customize_task", "validate_task")
_builder.add_edge("validate_task", END)
learning_graph = _builder.compile()


def build_weekly_task(*, levels: dict[str, str], weekly_hours: int, project_context: str,
                      market_claims: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    if weekly_hours < 1 or weekly_hours > 60:
        raise ValueError("Weekly hours must be between 1 and 60")
    result = learning_graph.invoke({"levels": levels, "weekly_hours": weekly_hours,
                                    "project_context": project_context, "market_claims": market_claims or []})
    return {"competency_key": result["objective_key"], "reason": result["reason"], "task": result["task"]}
