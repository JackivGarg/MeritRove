"""Candidate-owned Career Direction Planner endpoints."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.career.planner_graph import run_career_planner
from backend.career.planner_evidence import collect_planner_evidence
from backend.career.market_service import applicable_programmes
from backend.career.market_claim_service import approved_claims
from backend.career.market_observatory_service import location_country_code
from backend.career.planner_models import CareerEvidenceItem, CareerPlan, CareerPlanMilestone, CareerPlanProgressEvent
from backend.career.planner_schemas import CareerPlanRequest, MilestoneProgressUpdate
from backend.career.planner_service import ROLE_CATALOG, RUBRIC_VERSION
from backend.models import Candidate
from backend.services.cache_service import cache_service


router = APIRouter(prefix="/career/planner", tags=["Career Planner"])


def _loads(raw: str | None, fallback: Any) -> Any:
    try:
        return json.loads(raw) if raw else fallback
    except (TypeError, ValueError):
        return fallback


def _cache_key(candidate_id: int) -> str:
    return cache_service.key("candidate", candidate_id, "career-planner", "current")


def _invalidate(candidate_id: int) -> None:
    cache_service.delete(_cache_key(candidate_id))


def _attach_approved_market_claims(db: Session, request: CareerPlanRequest, result: dict[str, Any]) -> None:
    """Only scoped, fresh and reviewer-published claims may enter a plan."""
    country = location_country_code(request.location)
    if country != "IN" or request.employment_type == "either" or request.hiring_channel == "campus":
        return
    claims = approved_claims(db, role_key=result["goal"]["selected_role_key"], country_code=country,
                             employment_type=request.employment_type)
    if not claims:
        return
    skill_claims = [claim for claim in claims if claim["type"] == "skill_share"]
    pay_claims = [claim for claim in claims if claim["type"] == "pay_range"]
    result["market"] = {
        "state": "published", "title": "Reviewed tracked-board evidence",
        "message": (f"{len(skill_claims)} scoped skill observation(s) and {len(pay_claims)} pay observation(s) passed review. "
                    "These describe a selected online-board panel, not all hiring or your chance of an offer."),
        "last_updated": max(claim["period_end"] for claim in claims),
        "claims": claims,
    }
    for source in result["sources"]:
        if source.get("type") == "market":
            source.update(label="Reviewed employer-board panel", state=f"{len(claims)} published scoped claims")
    matching_pay = next((claim for claim in pay_claims if request.salary_basis == claim["payload"].get("basis")
                         and request.salary_frequency == claim["payload"].get("period")), None)
    if result["salary"].get("entered") and matching_pay:
        payload = matching_pay["payload"]
        result["salary"]["comparison_status"] = "scoped_panel_context"
        result["salary"]["message"] = (
            f"The tracked panel has {payload['numerator']} reviewed comparable disclosures among "
            f"{payload['denominator']} scoped postings ({payload['disclosure_rate']:.0%} reviewed pay coverage). "
            f"Their disclosed range-midpoint median is ₹{payload['median_disclosed_midpoint']:,.0f} "
            f"per {payload['period']} ({payload['basis']}); this is not a typical offer or salary guarantee."
        )


def _candidate_context(user) -> dict[str, Any]:
    return {
        "name": user.name,
        "skills": user.skills or "",
        "experience": user.experience or "",
        "target_roles": _loads(user.target_roles_json, []),
        "degree": user.degree or "",
        "graduation_year": user.graduation_year,
    }


def _milestone_payload(row: CareerPlanMilestone) -> dict[str, Any]:
    return {
        "id": row.id,
        "key": row.milestone_key,
        "phase": row.phase,
        "title": row.title,
        "description": row.description,
        "completion_condition": row.completion_condition,
        "action_route": row.action_route,
        "effort_hours": row.effort_hours,
        "planned_week": row.planned_week,
        "status": row.status,
    }


def _plan_payload(db: Session, row: CareerPlan) -> dict[str, Any]:
    payload = _loads(row.result_json, {})
    # Older plans called keyword matches "documented". Never repeat that
    # overstatement in the current UI; retain the saved historical JSON.
    if payload.get("analysis_version") == "career-planner-v1":
        for criterion in payload.get("criteria", []):
            if criterion.get("state") == "documented":
                criterion["state"] = "self_reported"
                criterion["reason"] = "This came from supplied text in an older plan and has not been assessed."
        payload["evidence_summary"] = {
            state: sum(item.get("state") == state for item in payload.get("criteria", []))
            for state in ("demonstrated", "indicated", "self_reported", "not_assessed")
        }
    payload.update({
        "id": row.id,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
        "is_active": row.is_active,
    })
    milestones = db.query(CareerPlanMilestone).filter(CareerPlanMilestone.plan_id == row.id).order_by(
        CareerPlanMilestone.position.asc(), CareerPlanMilestone.id.asc()
    ).all()
    payload["milestones"] = [_milestone_payload(item) for item in milestones]
    payload["next_action"] = next((item for item in payload["milestones"] if item["status"] != "completed"), None)
    original_input = _loads(row.input_json, {})
    payload["input"] = original_input
    if payload.get("market", {}).get("state") == "published":
        current_claims = approved_claims(
            db, role_key=row.target_role_key, country_code=location_country_code(row.location) or "",
            employment_type=original_input.get("employment_type", ""),
        )
        current_ids = {claim["id"] for claim in current_claims}
        saved_ids = {claim.get("id") for claim in payload["market"].get("claims", [])}
        if not saved_ids or not saved_ids <= current_ids:
            payload["market"] = {
                "state": "unavailable", "title": "Market evidence unavailable",
                "message": "The reviewed market panel behind this plan is no longer current. Your learning tasks remain available; replan after new claims pass review.",
                "claims": [],
            }
            if payload.get("salary", {}).get("comparison_status") == "scoped_panel_context":
                payload["salary"]["comparison_status"] = "unavailable"
                payload["salary"]["message"] = "The earlier panel pay comparison is no longer current; no comparable salary claim is available now."
    student = db.query(Candidate).filter(Candidate.id == row.candidate_id).first()
    payload["pathways"] = applicable_programmes(
        db,
        role_key=row.target_role_key,
        graduation_year=student.graduation_year if student else None,
        employment_type=original_input.get("employment_type", "either"),
        hiring_channel=original_input.get("hiring_channel", "unsure"),
    )
    return payload


@router.get("/admin/quality")
def planner_quality_dashboard(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Aggregate-only first internal roadmap QA view; no student payloads."""
    _, role = current_user
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    rows = db.query(CareerPlan).filter(CareerPlan.is_active.is_(True)).order_by(
        CareerPlan.updated_at.desc(), CareerPlan.id.desc()
    ).limit(200).all()
    roles: dict[str, int] = {}
    states = {key: 0 for key in ("demonstrated", "indicated", "self_reported", "not_assessed")}
    market_unavailable = 0
    legacy_plans = 0
    connected_evidence_plans = 0
    for row in rows:
        roles[row.target_role_label] = roles.get(row.target_role_label, 0) + 1
        payload = _loads(row.result_json, {})
        if payload.get("analysis_version") == "career-planner-v1":
            legacy_plans += 1
        if payload.get("observed_evidence"):
            connected_evidence_plans += 1
        if payload.get("market", {}).get("state") != "published":
            market_unavailable += 1
        for criterion in payload.get("criteria", []):
            state = criterion.get("state")
            if state == "documented":
                state = "self_reported"
            if state in states:
                states[state] += 1
    return {
        "rubric_version": RUBRIC_VERSION,
        "rubrics": [
            {
                "key": key,
                "label": rubric["label"],
                "criteria_count": len(rubric["criteria"]),
                "task_count": len(rubric["tasks"]),
                "review_status": "prototype; domain review pending",
            }
            for key, rubric in ROLE_CATALOG.items()
        ],
        "sample_limit": 200,
        "active_plans_sampled": len(rows),
        "role_counts": roles,
        "criterion_state_counts": states,
        "market_unavailable_plans": market_unavailable,
        "legacy_plans": legacy_plans,
        "connected_evidence_plans": connected_evidence_plans,
        "limitations": "Operational counts from up to 200 recent active plans; not plan-quality reviews or student outcomes.",
    }


@router.get("/current")
def current_plan(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Career planning is available to students")
    cache_key = _cache_key(user.id)
    cached = cache_service.get_json(cache_key)
    if isinstance(cached, dict) and (cached.get("plan") or {}).get("market", {}).get("state") != "published":
        return cached
    row = db.query(CareerPlan).filter(
        CareerPlan.candidate_id == user.id,
        CareerPlan.is_active.is_(True),
    ).order_by(CareerPlan.updated_at.desc(), CareerPlan.id.desc()).first()
    payload = {"plan": _plan_payload(db, row) if row else None}
    if not payload["plan"] or payload["plan"].get("market", {}).get("state") != "published":
        cache_service.set_json(cache_key, payload, 30)
    return payload


@router.post("/analyse", status_code=201)
def analyse_plan(
    request: CareerPlanRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Career planning is available to students")
    try:
        result = run_career_planner(_candidate_context(user), request, collect_planner_evidence(db, user.id))
        _attach_approved_market_claims(db, request, result)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Serialize replacement of the one active plan per candidate. The database
    # partial unique index remains the final integrity guard.
    db.query(Candidate).filter(Candidate.id == user.id).with_for_update().one()
    previous = db.query(CareerPlan).filter(
        CareerPlan.candidate_id == user.id,
        CareerPlan.is_active.is_(True),
    ).first()
    completed_keys: set[str] = set()
    if previous and previous.target_role_key == result["goal"]["selected_role_key"]:
        completed_keys = {
            key for (key,) in db.query(CareerPlanMilestone.milestone_key).filter(
                CareerPlanMilestone.plan_id == previous.id,
                CareerPlanMilestone.status == "completed",
            ).all()
        }
    db.query(CareerPlan).filter(
        CareerPlan.candidate_id == user.id,
        CareerPlan.is_active.is_(True),
    ).update({CareerPlan.is_active: False}, synchronize_session=False)
    goal = result["goal"]
    row = CareerPlan(
        candidate_id=user.id,
        goal_mode=request.goal_mode,
        target_role_key=goal["selected_role_key"],
        target_role_label=goal["selected_role_label"],
        target_date=request.target_date,
        location=request.location or None,
        work_preference=request.work_preference,
        weekly_hours=request.weekly_hours,
        desired_salary_amount=request.desired_salary_amount,
        salary_frequency=request.salary_frequency,
        salary_basis=request.salary_basis,
        input_json=request.model_dump_json(),
        result_json=json.dumps(result, ensure_ascii=False),
        analysis_version=result["analysis_version"],
        is_active=True,
    )
    db.add(row)
    db.flush()
    for evidence in request.evidence:
        db.add(CareerEvidenceItem(
            candidate_id=user.id,
            plan_id=row.id,
            evidence_type=evidence.evidence_type,
            title=evidence.title,
            details=evidence.details or None,
            link_url=str(evidence.link_url) if evidence.link_url else None,
        ))
    for position, milestone in enumerate(result["milestones"], start=1):
        db.add(CareerPlanMilestone(
            plan_id=row.id,
            milestone_key=milestone["key"],
            position=position,
            phase=milestone["phase"],
            title=milestone["title"],
            description=milestone["description"],
            completion_condition=milestone["completion_condition"],
            action_route=milestone.get("action_route"),
            effort_hours=milestone["effort_hours"],
            planned_week=milestone["planned_week"],
            status="completed" if milestone["key"] in completed_keys else "not_started",
        ))
    db.commit()
    db.refresh(row)
    _invalidate(user.id)
    return {"plan": _plan_payload(db, row)}


@router.post("/plans/{plan_id}/milestones/{milestone_id}/progress")
def update_milestone_progress(
    plan_id: int,
    milestone_id: int,
    update: MilestoneProgressUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Career planning is available to students")
    plan = db.query(CareerPlan).filter(CareerPlan.id == plan_id, CareerPlan.candidate_id == user.id).first()
    milestone = db.query(CareerPlanMilestone).filter(
        CareerPlanMilestone.id == milestone_id,
        CareerPlanMilestone.plan_id == plan_id,
    ).first()
    if not plan or not milestone:
        raise HTTPException(status_code=404, detail="Career plan milestone not found")
    milestone.status = update.status
    db.add(CareerPlanProgressEvent(
        plan_id=plan.id,
        milestone_id=milestone.id,
        candidate_id=user.id,
        status=update.status,
        note=update.note or None,
        created_at=datetime.now(UTC),
    ))
    db.commit()
    db.refresh(plan)
    _invalidate(user.id)
    return {"plan": _plan_payload(db, plan)}
