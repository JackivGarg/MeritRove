"""Deterministic persistence and assessment rules for weekly Career learning."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
import json
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.career.learning_catalog import (
    COMPETENCIES, DIAGNOSTIC_QUESTIONS, PACK_REVIEW_STATUS, PACK_ROLE, PACK_VERSION, RESOURCES, TASKS,
    diagnostic_public_questions,
)
from backend.career.learning_graph import build_weekly_task
from backend.career.learning_models import (
    CareerCompetencyState, CareerDiagnostic, CareerLearningEvent, CareerWeeklyAssessment,
    CareerWeeklyPlan, CareerWeeklySubmission,
)
from backend.career.learning_schemas import DiagnosticReviewInput, DiagnosticSubmission, WeeklyAssessmentInput, WeeklyFeedbackInput, WeeklySubmissionInput
from backend.career.planner_models import CareerPlan
from backend.career.market_claim_service import approved_claims
from backend.career.market_observatory_service import location_country_code
from backend.models import Candidate


class LearningError(ValueError):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def week_start(today: date | None = None) -> date:
    current = today or _today()
    return current - timedelta(days=current.weekday())


def active_career_plan(db: Session, candidate_id: int) -> CareerPlan | None:
    return db.query(CareerPlan).filter(
        CareerPlan.candidate_id == candidate_id, CareerPlan.is_active.is_(True),
    ).order_by(CareerPlan.id.desc()).first()


def _diagnostic(db: Session, candidate_id: int) -> CareerDiagnostic | None:
    return db.query(CareerDiagnostic).filter(
        CareerDiagnostic.candidate_id == candidate_id,
        CareerDiagnostic.role_key == PACK_ROLE,
        CareerDiagnostic.pack_version == PACK_VERSION,
    ).first()


def _levels(db: Session, candidate_id: int, *, now: datetime | None = None) -> dict[str, str]:
    now = now or datetime.now(UTC)
    rows = db.query(CareerCompetencyState).filter(
        CareerCompetencyState.candidate_id == candidate_id,
        CareerCompetencyState.role_key == PACK_ROLE,
    ).all()
    return {
        row.competency_key: (
            "stale" if row.level == "demonstrated" and row.review_due_at
            and row.review_due_at.replace(tzinfo=row.review_due_at.tzinfo or UTC) <= now else row.level
        ) for row in rows
    }


def _mentor_signal(db: Session, candidate_id: int, *, now: datetime | None = None) -> dict:
    """Two different difficult/blocked weeks in 28 days warrant human support."""
    cutoff = (now or datetime.now(UTC)) - timedelta(days=28)
    rows = db.query(CareerWeeklyPlan).filter(
        CareerWeeklyPlan.candidate_id == candidate_id,
        CareerWeeklyPlan.feedback_flag.in_(("too_hard", "blocked")),
        CareerWeeklyPlan.updated_at >= cutoff,
    ).order_by(CareerWeeklyPlan.updated_at.desc()).limit(3).all()
    return {"recommended": len(rows) >= 2, "recent_difficult_weeks": len(rows),
            "message": "Ask a mentor to review the workload and prerequisite gap." if len(rows) >= 2 else ""}


def mentor_queue(db: Session, *, now: datetime | None = None) -> list[dict]:
    cutoff = (now or datetime.now(UTC)) - timedelta(days=28)
    rows = db.query(CareerWeeklyPlan.candidate_id, func.count(CareerWeeklyPlan.id)).filter(
        CareerWeeklyPlan.feedback_flag.in_(("too_hard", "blocked")),
        CareerWeeklyPlan.updated_at >= cutoff,
    ).group_by(CareerWeeklyPlan.candidate_id).having(func.count(CareerWeeklyPlan.id) >= 2).limit(50).all()
    return [{"candidate_id": candidate_id, "recent_difficult_weeks": count,
             "message": "Ask a mentor to review the workload and prerequisite gap."} for candidate_id, count in rows]


def _get_or_create_level(db: Session, candidate_id: int, key: str) -> CareerCompetencyState:
    row = db.query(CareerCompetencyState).filter(
        CareerCompetencyState.candidate_id == candidate_id,
        CareerCompetencyState.role_key == PACK_ROLE,
        CareerCompetencyState.competency_key == key,
    ).first()
    if row:
        return row
    row = CareerCompetencyState(candidate_id=candidate_id, role_key=PACK_ROLE, competency_key=key, level="unassessed", version=1)
    db.add(row)
    return row


def _event(db: Session, candidate_id: int, event_type: str, weekly_plan_id: int | None = None, **payload: object) -> None:
    db.add(CareerLearningEvent(
        candidate_id=candidate_id, weekly_plan_id=weekly_plan_id,
        event_type=event_type, payload_json=payload,
    ))


def catalog_payload() -> dict:
    return {
        "role_key": PACK_ROLE, "pack_version": PACK_VERSION, "review_status": PACK_REVIEW_STATUS,
        "diagnostic_questions": diagnostic_public_questions(),
        "microtask_prompt": "Describe one invalid request to a small API, the response it should return, and one test that would prove the behavior. If you have code, explain the choice you made in it.",
        "competency_count": len(COMPETENCIES),
    }


def save_diagnostic(db: Session, candidate_id: int, request: DiagnosticSubmission) -> CareerDiagnostic:
    plan = active_career_plan(db, candidate_id)
    if not plan:
        raise LearningError("Build a Career Direction plan before starting the diagnostic", 409)
    if plan.target_role_key != PACK_ROLE:
        raise LearningError("The weekly learning pilot currently supports Junior Backend Developer only", 409)
    db.query(Candidate).filter(Candidate.id == candidate_id).with_for_update().one()
    existing = _diagnostic(db, candidate_id)
    if existing:
        return existing
    expected_ids = {question["id"] for question in DIAGNOSTIC_QUESTIONS}
    if set(request.answers) != expected_ids:
        raise LearningError("Answer each diagnostic question exactly once")
    scores: dict[str, bool] = {}
    now = datetime.now(UTC)
    for question in DIAGNOSTIC_QUESTIONS:
        key = question["competency"]
        correct = request.answers[question["id"]] == question["answer"]
        scores[key] = correct
        state = _get_or_create_level(db, candidate_id, key)
        if correct and state.level == "unassessed":
            state.level = "introduced"
            state.evidence_origin = "diagnostic_quiz"
            state.evidence_ref = question["id"]
            state.last_evidence_at = now
            state.version += 1
    row = CareerDiagnostic(
        candidate_id=candidate_id, role_key=PACK_ROLE, pack_version=PACK_VERSION,
        answers_json=request.answers, score_json=scores,
        microtask_response=request.microtask_response,
        project_context=request.project_context,
        project_url=str(request.project_url) if request.project_url else None,
        needs_review=True,
    )
    db.add(row)
    _event(db, candidate_id, "diagnostic_submitted", correct_count=sum(scores.values()), question_count=len(scores))
    db.commit()
    db.refresh(row)
    return row


def _task_payload(row: CareerWeeklyPlan) -> dict:
    return {
        "id": row.id, "career_plan_id": row.career_plan_id, "week_start": row.week_start.isoformat(),
        "role_key": row.role_key, "pack_version": row.pack_version,
        "competency_key": row.competency_key, "reason": row.reason,
        "task": row.task_snapshot_json, "status": row.status, "feedback_flag": row.feedback_flag,
        "version": row.version, "updated_at": row.updated_at.isoformat(),
    }


def _submission_payload(row: CareerWeeklySubmission, assessment: CareerWeeklyAssessment | None = None) -> dict:
    return {
        "id": row.id, "weekly_plan_id": row.weekly_plan_id, "revision": row.revision,
        "artifact_url": row.artifact_url, "commit_sha": row.commit_sha,
        "explanation": row.explanation, "verification_answer": row.verification_answer,
        "status": row.status, "created_at": row.created_at.isoformat(),
        "assessment": {
            "decision": assessment.decision, "rubric": assessment.rubric_json,
            "feedback": assessment.feedback, "created_at": assessment.created_at.isoformat(),
        } if assessment else None,
    }


def _learning_path(plan: CareerPlan, levels: dict[str, str], today: date) -> dict:
    steps = []
    remaining_hours = 0
    for key, competency in COMPETENCIES.items():
        level = levels.get(key, "unassessed")
        learning_minutes = sum(RESOURCES[resource_id]["minutes"] for resource_id in competency["resource_ids"])
        effort = TASKS[key]["estimated_hours"] + (learning_minutes + 59) // 60
        if level != "demonstrated":
            remaining_hours += effort
        steps.append({
            "key": key, "label": competency["label"], "level": level,
            "prerequisites": list(competency["prerequisites"]),
            "estimated_hours": effort,
            "unlocked": all(levels.get(parent) == "demonstrated" for parent in competency["prerequisites"]),
        })
    weeks_available = max(0, (plan.target_date - today).days // 7)
    effective_weekly_hours = max(1, int(plan.weekly_hours * 0.8))
    estimated_weeks = (remaining_hours + effective_weekly_hours - 1) // effective_weekly_hours
    return {
        "steps": steps, "remaining_pilot_hours": remaining_hours,
        "effective_weekly_hours": effective_weekly_hours,
        "estimated_pilot_weeks": estimated_weeks, "weeks_to_target": weeks_available,
        "fits_pilot_subset": estimated_weeks <= weeks_available,
        "limitation": "This estimates only the eight pilot learning tasks, with a 20% time buffer. It is not total career readiness, hiring likelihood, or a salary forecast.",
    }


def current_payload(db: Session, candidate_id: int, *, today: date | None = None) -> dict:
    plan = active_career_plan(db, candidate_id)
    diagnostic = _diagnostic(db, candidate_id) if plan and plan.target_role_key == PACK_ROLE else None
    week = week_start(today)
    weekly = db.query(CareerWeeklyPlan).filter(
        CareerWeeklyPlan.candidate_id == candidate_id,
        CareerWeeklyPlan.week_start == week,
    ).first() if plan else None
    if weekly and weekly.role_key != plan.target_role_key:
        weekly = None
    latest_submission = None
    if weekly:
        row = db.query(CareerWeeklySubmission).filter(
            CareerWeeklySubmission.weekly_plan_id == weekly.id,
        ).order_by(CareerWeeklySubmission.revision.desc()).first()
        if row:
            assessment = db.query(CareerWeeklyAssessment).filter(CareerWeeklyAssessment.submission_id == row.id).first()
            latest_submission = _submission_payload(row, assessment)
    levels = _levels(db, candidate_id) if plan and plan.target_role_key == PACK_ROLE else {}
    return {
        "supported": bool(plan and plan.target_role_key == PACK_ROLE),
        "needs_career_plan": plan is None,
        "diagnostic": {
            "id": diagnostic.id, "score": diagnostic.score_json,
            "needs_review": diagnostic.needs_review, "created_at": diagnostic.created_at.isoformat(),
        } if diagnostic else None,
        "weekly_plan": _task_payload(weekly) if weekly else None,
        "weekly_needs_refresh": bool(weekly and weekly.career_plan_id != plan.id and weekly.status == "active"),
        "latest_submission": latest_submission,
        "competencies": [
            {"key": key, "label": item["label"], "level": levels.get(key, "unassessed")}
            for key, item in COMPETENCIES.items()
        ] if plan and plan.target_role_key == PACK_ROLE else [],
        "learning_path": _learning_path(plan, levels, today or _today()) if plan and plan.target_role_key == PACK_ROLE else None,
        "mentor_signal": _mentor_signal(db, candidate_id) if plan and plan.target_role_key == PACK_ROLE else None,
        "catalog": {"pack_version": PACK_VERSION, "review_status": PACK_REVIEW_STATUS},
    }


def ensure_weekly_plan(db: Session, candidate_id: int, *, today: date | None = None) -> CareerWeeklyPlan:
    plan = active_career_plan(db, candidate_id)
    if not plan:
        raise LearningError("Build a Career Direction plan first", 409)
    if plan.target_role_key != PACK_ROLE:
        raise LearningError("This weekly learning pilot currently supports Junior Backend Developer only", 409)
    diagnostic = _diagnostic(db, candidate_id)
    if not diagnostic:
        raise LearningError("Complete the short diagnostic before generating a weekly plan", 409)
    # Serializes simultaneous requests for the same student's week. The unique
    # candidate/week database constraint is the final concurrency guard.
    db.query(Candidate).filter(Candidate.id == candidate_id).with_for_update().one()
    start = week_start(today)
    existing = db.query(CareerWeeklyPlan).filter(
        CareerWeeklyPlan.candidate_id == candidate_id,
        CareerWeeklyPlan.week_start == start,
    ).first()
    if existing and existing.role_key == PACK_ROLE and existing.career_plan_id == plan.id:
        return existing
    if existing and db.query(CareerWeeklySubmission.id).filter(CareerWeeklySubmission.weekly_plan_id == existing.id).first():
        if existing.role_key == PACK_ROLE:
            return existing  # Keep the accepted task and its assessment trail.
        raise LearningError("A submission for another role already exists this week; its review must finish first", 409)
    try:
        plan_input = json.loads(plan.input_json or "{}")
    except (ValueError, TypeError):
        plan_input = {}
    market_claims = []
    if location_country_code(plan.location) == "IN" and plan_input.get("employment_type") in {"full_time", "internship"} and plan_input.get("hiring_channel") != "campus":
        market_claims = approved_claims(db, role_key=PACK_ROLE, country_code="IN",
                                        employment_type=plan_input["employment_type"])
    generated = build_weekly_task(
        levels=_levels(db, candidate_id), weekly_hours=plan.weekly_hours,
        project_context=diagnostic.project_context,
        market_claims=market_claims,
    )
    if existing:
        _event(db, candidate_id, "weekly_plan_superseded", existing.id, old_role=existing.role_key)
        existing.career_plan_id = plan.id
        existing.role_key = PACK_ROLE
        existing.pack_version = PACK_VERSION
        existing.competency_key = generated["competency_key"]
        existing.task_key = generated["task"]["template_key"]
        existing.task_snapshot_json = generated["task"]
        existing.reason = generated["reason"]
        existing.status = "active"
        existing.version += 1
        row = existing
    else:
        row = CareerWeeklyPlan(
            candidate_id=candidate_id, career_plan_id=plan.id, week_start=start,
            role_key=PACK_ROLE, pack_version=PACK_VERSION,
            competency_key=generated["competency_key"], task_key=generated["task"]["template_key"],
            task_snapshot_json=generated["task"], reason=generated["reason"], status="active",
        )
        db.add(row)
        db.flush()
    _event(db, candidate_id, "weekly_plan_created", row.id, competency_key=row.competency_key, pack_version=PACK_VERSION)
    db.commit()
    db.refresh(row)
    return row


def save_feedback(db: Session, candidate_id: int, weekly_plan_id: int, request: WeeklyFeedbackInput) -> CareerWeeklyPlan:
    db.query(Candidate).filter(Candidate.id == candidate_id).with_for_update().one()
    row = db.query(CareerWeeklyPlan).filter(
        CareerWeeklyPlan.id == weekly_plan_id, CareerWeeklyPlan.candidate_id == candidate_id,
    ).first()
    if not row:
        raise LearningError("Weekly plan not found", 404)
    if row.version != request.expected_plan_version:
        raise LearningError("This weekly plan changed; refresh before sending feedback", 409)
    if row.status != "active":
        raise LearningError("Feedback can change only an active, unsubmitted task", 409)
    task = dict(row.task_snapshot_json)
    if request.flag in {"too_hard", "blocked"}:
        task["instructions"] = task["fallback"]
        task["is_fallback"] = True
        task["checks"] = list(TASKS[row.task_key]["fallback_checks"])
        task["estimated_hours"] = max(1, min(task["estimated_hours"], 2))
    elif request.flag == "resource_unavailable":
        task["resources"] = []
        task["context_note"] += " An approved resource was unavailable; continue with the task contract and request support."
    elif request.flag == "irrelevant":
        task["context_note"] = "Use the neutral task-tracker scenario while a reviewer checks relevance."
    row.task_snapshot_json = task
    row.feedback_flag = request.flag
    row.version += 1
    _event(db, candidate_id, "weekly_task_feedback", row.id, flag=request.flag, note=request.note)
    db.commit()
    db.refresh(row)
    return row


def save_submission(db: Session, candidate_id: int, weekly_plan_id: int, request: WeeklySubmissionInput) -> CareerWeeklySubmission:
    db.query(Candidate).filter(Candidate.id == candidate_id).with_for_update().one()
    key = str(request.idempotency_key)
    duplicate = db.query(CareerWeeklySubmission).filter(
        CareerWeeklySubmission.candidate_id == candidate_id,
        CareerWeeklySubmission.idempotency_key == key,
    ).first()
    if duplicate:
        if duplicate.weekly_plan_id != weekly_plan_id:
            raise LearningError("Idempotency key was used for another task", 409)
        if (duplicate.artifact_url != str(request.artifact_url) or duplicate.commit_sha != request.commit_sha
                or duplicate.explanation != request.explanation or duplicate.verification_answer != request.verification_answer):
            raise LearningError("Idempotency key was reused with different submission content", 409)
        return duplicate
    row = db.query(CareerWeeklyPlan).filter(
        CareerWeeklyPlan.id == weekly_plan_id, CareerWeeklyPlan.candidate_id == candidate_id,
    ).first()
    if not row:
        raise LearningError("Weekly plan not found", 404)
    if row.version != request.expected_plan_version:
        raise LearningError("This weekly plan changed; refresh before submitting", 409)
    if row.status not in {"active", "needs_revision"}:
        raise LearningError("This task is not open for submission", 409)
    latest = db.query(CareerWeeklySubmission).filter(
        CareerWeeklySubmission.weekly_plan_id == row.id,
    ).order_by(CareerWeeklySubmission.revision.desc()).first()
    if latest and latest.status != "needs_revision":
        raise LearningError("Your latest submission is still being reviewed", 409)
    submission = CareerWeeklySubmission(
        candidate_id=candidate_id, weekly_plan_id=row.id,
        revision=(latest.revision + 1) if latest else 1,
        idempotency_key=key, artifact_url=str(request.artifact_url), commit_sha=request.commit_sha,
        explanation=request.explanation, verification_answer=request.verification_answer,
        status="submitted",
    )
    db.add(submission)
    row.status = "submitted"
    row.version += 1
    _event(db, candidate_id, "weekly_task_submitted", row.id, revision=submission.revision)
    db.commit()
    db.refresh(submission)
    return submission


def assess_submission(db: Session, reviewer_id: int, submission_id: int, request: WeeklyAssessmentInput) -> CareerWeeklyAssessment:
    submission = db.query(CareerWeeklySubmission).filter(CareerWeeklySubmission.id == submission_id).with_for_update().first()
    if not submission:
        raise LearningError("Submission not found", 404)
    existing = db.query(CareerWeeklyAssessment).filter(CareerWeeklyAssessment.submission_id == submission_id).first()
    if existing:
        raise LearningError("This submission already has an assessment", 409)
    plan = db.query(CareerWeeklyPlan).filter(CareerWeeklyPlan.id == submission.weekly_plan_id).with_for_update().one()
    required_checks = plan.task_snapshot_json.get("checks") or []
    if set(request.check_results) != set(required_checks):
        raise LearningError("Assess every task-contract check exactly once")
    if request.decision == "verified" and not (
        request.artifact_inspected and request.followup_understood and all(request.check_results.values())
    ):
        raise LearningError("Verification requires inspected work, an understood follow-up, and every rubric check")
    assessment = CareerWeeklyAssessment(
        submission_id=submission.id, reviewer_id=reviewer_id,
        decision=request.decision,
        rubric_json={"checks": request.check_results, "artifact_inspected": request.artifact_inspected,
                     "followup_understood": request.followup_understood},
        feedback=request.feedback,
    )
    db.add(assessment)
    submission.status = request.decision
    plan.status = request.decision
    plan.version += 1
    if request.decision == "verified":
        competency = _get_or_create_level(db, submission.candidate_id, plan.competency_key)
        competency.level = "practiced" if plan.task_snapshot_json.get("is_fallback") else "demonstrated"
        competency.evidence_origin = "human_assessed_artifact"
        competency.evidence_ref = f"weekly_submission:{submission.id}"
        competency.last_evidence_at = datetime.now(UTC)
        # A reminder only; it does not automatically downgrade proficiency.
        competency.review_due_at = datetime.now(UTC) + timedelta(days=90)
        competency.version += 1
    _event(db, submission.candidate_id, "weekly_task_assessed", plan.id,
           decision=request.decision, submission_id=submission.id, reviewer_id=reviewer_id)
    db.commit()
    db.refresh(assessment)
    return assessment


def admin_quality_payload(db: Session) -> dict:
    return {
        "pack_version": PACK_VERSION,
        "pack_review_status": PACK_REVIEW_STATUS,
        "competencies": len(COMPETENCIES),
        "diagnostics": db.query(func.count(CareerDiagnostic.id)).scalar() or 0,
        "diagnostics_awaiting_review": db.query(func.count(CareerDiagnostic.id)).filter(CareerDiagnostic.needs_review.is_(True)).scalar() or 0,
        "weekly_plans": db.query(func.count(CareerWeeklyPlan.id)).scalar() or 0,
        "submissions_awaiting_review": db.query(func.count(CareerWeeklySubmission.id)).filter(CareerWeeklySubmission.status == "submitted").scalar() or 0,
        "verified_submissions": db.query(func.count(CareerWeeklySubmission.id)).filter(CareerWeeklySubmission.status == "verified").scalar() or 0,
        "revision_requests": db.query(func.count(CareerWeeklySubmission.id)).filter(CareerWeeklySubmission.status == "needs_revision").scalar() or 0,
        "feedback_events": db.query(func.count(CareerLearningEvent.id)).filter(CareerLearningEvent.event_type == "weekly_task_feedback").scalar() or 0,
        "stale_competencies": db.query(func.count(CareerCompetencyState.id)).filter(
            CareerCompetencyState.level == "demonstrated", CareerCompetencyState.review_due_at <= datetime.now(UTC),
        ).scalar() or 0,
        "limitations": "Operational counts, not evidence that the pilot improves learning or hiring outcomes.",
    }


def review_diagnostic(db: Session, reviewer_id: int, diagnostic_id: int, request: DiagnosticReviewInput) -> CareerDiagnostic:
    row = db.query(CareerDiagnostic).filter(CareerDiagnostic.id == diagnostic_id).with_for_update().first()
    if not row:
        raise LearningError("Diagnostic not found", 404)
    if not row.needs_review:
        raise LearningError("Diagnostic already reviewed", 409)
    row.needs_review = False
    if request.decision == "practiced":
        competency = _get_or_create_level(db, row.candidate_id, "api_testing")
        if competency.level in {"unassessed", "introduced"}:
            competency.level = "practiced"
            competency.evidence_origin = "human_reviewed_diagnostic"
            competency.evidence_ref = f"diagnostic:{row.id}"
            competency.last_evidence_at = datetime.now(UTC)
            competency.version += 1
    _event(db, row.candidate_id, "diagnostic_reviewed", decision=request.decision,
           reviewer_id=reviewer_id, diagnostic_id=row.id, note=request.note)
    db.commit()
    db.refresh(row)
    return row
