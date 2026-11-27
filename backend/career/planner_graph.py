"""Small LangGraph workflow for a deterministic, inspectable career plan."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from backend.career.planner_schemas import CareerPlanRequest
from backend.career.planner_service import build_plan_payload


class PlannerState(TypedDict, total=False):
    profile: dict[str, Any]
    request: CareerPlanRequest
    observed_signals: list[dict[str, Any]]
    plan: dict[str, Any]


def _build_plan_node(state: PlannerState) -> PlannerState:
    return {"plan": build_plan_payload(state["profile"], state["request"], observed_signals=state.get("observed_signals"))}


def _validate_plan_node(state: PlannerState) -> PlannerState:
    plan = state["plan"]
    milestones = plan.get("milestones") or []
    if not milestones or any(item.get("planned_week", 0) < 1 for item in milestones):
        raise ValueError("The planner could not produce a valid milestone schedule")
    return state


_graph = StateGraph(PlannerState)
_graph.add_node("build_plan", _build_plan_node)
_graph.add_node("validate_plan", _validate_plan_node)
_graph.add_edge(START, "build_plan")
_graph.add_edge("build_plan", "validate_plan")
_graph.add_edge("validate_plan", END)
career_planner_graph = _graph.compile()


def run_career_planner(
    profile: dict[str, Any], request: CareerPlanRequest, observed_signals: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    result = career_planner_graph.invoke({"profile": profile, "request": request, "observed_signals": observed_signals or []})
    return result["plan"]
