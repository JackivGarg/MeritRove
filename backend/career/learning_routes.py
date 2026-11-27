"""Candidate weekly learning and admin assessment endpoints."""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.career.learning_models import CareerDiagnostic, CareerWeeklyPlan, CareerWeeklySubmission
from backend.career.learning_schemas import (
    DiagnosticReviewInput, DiagnosticSubmission, WeeklyAssessmentInput,
    WeeklyFeedbackInput, WeeklySubmissionInput,
)
from backend.career.learning_service import (
    LearningError, admin_quality_payload, assess_submission, catalog_payload,
    active_career_plan, current_payload, ensure_weekly_plan, mentor_queue, review_diagnostic, save_diagnostic,
    save_feedback, save_submission,
)
from backend.career.learning_catalog import PACK_ROLE


router = APIRouter(prefix="/career/learning", tags=["Career Weekly Learning"])
TABLES = {
    "career_diagnostics", "career_competency_states", "career_weekly_plans",
    "career_weekly_submissions", "career_weekly_assessments", "career_learning_events",
}


def _candidate(current_user) -> int:
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Student access required")
    return user.id


def _pilot_allowed(candidate_id: int) -> bool:
    # Closed by default. Curriculum and human-review capacity must be signed
    # off before specific student IDs are enrolled in the pilot.
    ids = {item.strip() for item in os.getenv("CAREER_LEARNING_PILOT_CANDIDATE_IDS", "").split(",") if item.strip()}
    return str(candidate_id) in ids


def _pilot_candidate(current_user) -> int:
    candidate_id = _candidate(current_user)
    if not _pilot_allowed(candidate_id):
        raise HTTPException(status_code=403, detail="This weekly learning pilot is not enabled for your account")
    return candidate_id


def _admin(current_user) -> int:
    user, role = current_user
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user.id


def _ready(db: Session) -> bool:
    return TABLES <= set(inspect(db.bind).get_table_names())


def _require_ready(db: Session) -> None:
    if not _ready(db):
        raise HTTPException(status_code=503, detail="Career learning migration is not installed")


def _raise_learning(exc: LearningError):
    raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/catalog")
def learning_catalog(current_user=Depends(get_current_user)):
    _pilot_candidate(current_user)
    return catalog_payload()


@router.get("/current")
def learning_current(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    candidate_id = _candidate(current_user)
    plan = active_career_plan(db, candidate_id)
    if plan and plan.target_role_key != PACK_ROLE:
        return {
            "ready": True, "supported": False,
            "message": f"Guided weekly learning is not available for {plan.target_role_label} yet. Your role roadmap and milestones remain available.",
        }
    if not _pilot_allowed(candidate_id):
        return {"ready": False, "message": "The guided weekly pilot is not enabled for this account yet. Your existing roadmap remains available."}
    if not _ready(db):
        return {"ready": False, "message": "The weekly learning database migration is not installed yet."}
    return {"ready": True, **current_payload(db, candidate_id)}


@router.post("/diagnostic", status_code=201)
def submit_diagnostic(request: DiagnosticSubmission, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    candidate_id = _pilot_candidate(current_user)
    _require_ready(db)
    try:
        save_diagnostic(db, candidate_id, request)
        return {"ready": True, **current_payload(db, candidate_id)}
    except LearningError as exc:
        _raise_learning(exc)


@router.post("/weekly", status_code=201)
def generate_weekly_plan(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    candidate_id = _pilot_candidate(current_user)
    _require_ready(db)
    try:
        ensure_weekly_plan(db, candidate_id)
        return {"ready": True, **current_payload(db, candidate_id)}
    except LearningError as exc:
        _raise_learning(exc)


@router.post("/weekly/{weekly_plan_id}/feedback")
def weekly_feedback(weekly_plan_id: int, request: WeeklyFeedbackInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    candidate_id = _pilot_candidate(current_user)
    _require_ready(db)
    try:
        save_feedback(db, candidate_id, weekly_plan_id, request)
        return {"ready": True, **current_payload(db, candidate_id)}
    except LearningError as exc:
        _raise_learning(exc)


@router.post("/weekly/{weekly_plan_id}/submissions", status_code=201)
def submit_weekly_work(weekly_plan_id: int, request: WeeklySubmissionInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    candidate_id = _pilot_candidate(current_user)
    _require_ready(db)
    try:
        save_submission(db, candidate_id, weekly_plan_id, request)
        return {"ready": True, **current_payload(db, candidate_id)}
    except LearningError as exc:
        _raise_learning(exc)


@router.get("/admin/quality")
def learning_admin_quality(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _admin(current_user)
    if not _ready(db):
        return {"ready": False, "message": "The career learning migration is not installed yet."}
    return {"ready": True, **admin_quality_payload(db)}


@router.get("/admin/review-queue")
def learning_review_queue(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _admin(current_user)
    _require_ready(db)
    diagnostics = db.query(CareerDiagnostic).filter(
        CareerDiagnostic.needs_review.is_(True),
    ).order_by(CareerDiagnostic.created_at.asc()).limit(50).all()
    submissions = db.query(CareerWeeklySubmission).filter(
        CareerWeeklySubmission.status == "submitted",
    ).order_by(CareerWeeklySubmission.created_at.asc()).limit(50).all()
    plan_ids = {row.weekly_plan_id for row in submissions}
    plans = {row.id: row for row in db.query(CareerWeeklyPlan).filter(CareerWeeklyPlan.id.in_(plan_ids)).all()} if plan_ids else {}
    return {
        "diagnostics": [{
            "id": row.id, "candidate_id": row.candidate_id,
            "microtask_response": row.microtask_response,
            "score": row.score_json, "created_at": row.created_at.isoformat(),
        } for row in diagnostics],
        "submissions": [{
            "id": row.id, "candidate_id": row.candidate_id,
            "weekly_plan_id": row.weekly_plan_id, "artifact_url": row.artifact_url,
            "commit_sha": row.commit_sha, "explanation": row.explanation,
            "verification_answer": row.verification_answer,
            "checks": plans[row.weekly_plan_id].task_snapshot_json.get("checks", []) if row.weekly_plan_id in plans else [],
            "verification_question": plans[row.weekly_plan_id].task_snapshot_json.get("verification_question", "") if row.weekly_plan_id in plans else "",
            "created_at": row.created_at.isoformat(),
        } for row in submissions],
        "mentor_recommendations": mentor_queue(db),
        "limitations": "The queue requires a human reviewer; links and submitted text are untrusted inputs.",
    }


@router.post("/admin/diagnostics/{diagnostic_id}/review")
def admin_review_diagnostic(diagnostic_id: int, request: DiagnosticReviewInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    reviewer_id = _admin(current_user)
    _require_ready(db)
    try:
        review_diagnostic(db, reviewer_id, diagnostic_id, request)
        return {"status": "reviewed"}
    except LearningError as exc:
        _raise_learning(exc)


@router.post("/admin/submissions/{submission_id}/assess")
def admin_assess_submission(submission_id: int, request: WeeklyAssessmentInput, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    reviewer_id = _admin(current_user)
    _require_ready(db)
    try:
        assessment = assess_submission(db, reviewer_id, submission_id, request)
        return {"status": assessment.decision, "assessment_id": assessment.id}
    except LearningError as exc:
        _raise_learning(exc)
