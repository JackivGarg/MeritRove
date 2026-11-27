"""Query and integrity logic for the Career Mission proof loop."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import case, func, inspect, or_
from sqlalchemy.orm import Session

from backend.career.mission_catalog import TRACK_LABELS, mission_template, mission_templates_for_track, normalize_track
from backend.career.mission_models import (
    CareerMissionAssignment,
    CareerMissionPeerReview,
    CareerMissionSubmission,
    CareerProofProfile,
)
from backend.career.mission_schemas import CareerProofSettingsUpdate, MissionPeerReviewRequest, MissionSubmissionRequest
from backend.career.mission_verification import verify_submission_contract
from backend.career.planner_models import CareerPlan, CareerPlanMilestone
from backend.models import Candidate


ACTIVE_MISSION_STATUSES = ("assigned", "in_progress")
REQUIRED_QUALIFIED_REVIEWS = 3


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _loads(value: str | None, fallback: Any) -> Any:
    try:
        return json.loads(value) if value else fallback
    except (TypeError, ValueError):
        return fallback


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _active_plan(db: Session, candidate_id: int) -> CareerPlan | None:
    return db.query(CareerPlan).filter(
        CareerPlan.candidate_id == candidate_id,
        CareerPlan.is_active.is_(True),
    ).order_by(CareerPlan.updated_at.desc(), CareerPlan.id.desc()).first()


def _candidate_track(db: Session, candidate: Candidate) -> tuple[str, CareerPlan | None]:
    plan = _active_plan(db, candidate.id)
    if plan:
        return normalize_track(plan.target_role_key), plan
    profile_roles = _loads(candidate.target_roles_json, [])
    first_role = next((str(item) for item in profile_roles if str(item).strip()), "") if isinstance(profile_roles, list) else ""
    return normalize_track(first_role), None


def _assignment_submission(db: Session, assignment_id: int) -> CareerMissionSubmission | None:
    return db.query(CareerMissionSubmission).filter(CareerMissionSubmission.assignment_id == assignment_id).first()


def _assignment_payload(db: Session, assignment: CareerMissionAssignment) -> dict[str, Any]:
    submission = _assignment_submission(db, assignment.id)
    verification = _loads(submission.verification_json if submission else None, {})
    template = mission_template(assignment.mission_key) or {}
    return {
        "id": assignment.id,
        "mission_key": assignment.mission_key,
        "track": assignment.track,
        "track_label": TRACK_LABELS.get(assignment.track, assignment.track.replace("_", " ").title()),
        "title": assignment.title,
        "competency": assignment.competency,
        "duration_days": assignment.duration_days,
        "cadence": template.get("cadence", "biweekly" if assignment.duration_days >= 14 else "weekly"),
        "mission_type": template.get("mission_type", "practical_build"),
        "mission_type_label": template.get("mission_type_label", "Practical build"),
        "status": assignment.status,
        "instructions": _loads(assignment.instructions_json, []),
        "contract": _loads(assignment.contract_json, {}),
        "started_at": _iso(assignment.started_at),
        "due_at": _iso(assignment.due_at),
        "submitted_at": _iso(assignment.submitted_at),
        "submission": _submission_payload(submission, verification) if submission else None,
    }


def _submission_payload(row: CareerMissionSubmission | None, verification: dict[str, Any] | None = None) -> dict[str, Any] | None:
    if not row:
        return None
    payload = verification if verification is not None else _loads(row.verification_json, {})
    return {
        "id": row.id,
        "repository_url": row.repository_url,
        "commit_sha": row.commit_sha,
        "deployment_url": row.deployment_url,
        "demo_url": row.demo_url,
        "reflection": row.reflection,
        "declared_files": _loads(row.declared_files_json, []),
        "verification_state": row.verification_state,
        "verification": payload,
        "is_public": bool(row.is_public),
        "submitted_at": _iso(row.submitted_at),
        "updated_at": _iso(row.updated_at),
    }


def _review_requirement(db: Session, candidate_id: int) -> dict[str, Any]:
    latest_completion = db.query(CareerMissionAssignment).filter(
        CareerMissionAssignment.candidate_id == candidate_id,
        CareerMissionAssignment.status == "completed",
        CareerMissionAssignment.submitted_at.is_not(None),
    ).order_by(CareerMissionAssignment.submitted_at.desc(), CareerMissionAssignment.id.desc()).first()
    if not latest_completion:
        return {
            "required": 0,
            "completed": 0,
            "remaining": 0,
            "unlocked": True,
            "message": "Your first mission is open. After delivery, contribute three thoughtful peer reviews before claiming another one.",
        }
    completed = db.query(func.count(CareerMissionPeerReview.id)).filter(
        CareerMissionPeerReview.reviewer_id == candidate_id,
        CareerMissionPeerReview.is_qualified.is_(True),
        CareerMissionPeerReview.created_at >= latest_completion.submitted_at,
    ).scalar() or 0
    remaining = max(0, REQUIRED_QUALIFIED_REVIEWS - int(completed))
    return {
        "required": REQUIRED_QUALIFIED_REVIEWS,
        "completed": int(completed),
        "remaining": remaining,
        "unlocked": remaining == 0,
        "message": "Give three specific peer reviews after your last completed mission to unlock the next claim.",
    }


def _catalog_payload(track: str, requirement: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            **template,
            "track_label": TRACK_LABELS.get(track, track.replace("_", " ").title()),
            "claim_locked": not requirement["unlocked"],
        }
        for template in mission_templates_for_track(track)
    ]


def mission_dashboard(db: Session, candidate: Candidate) -> dict[str, Any]:
    track, plan = _candidate_track(db, candidate)
    active = db.query(CareerMissionAssignment).filter(
        CareerMissionAssignment.candidate_id == candidate.id,
        CareerMissionAssignment.status.in_(ACTIVE_MISSION_STATUSES),
    ).order_by(CareerMissionAssignment.due_at.asc(), CareerMissionAssignment.id.desc()).first()
    requirement = _review_requirement(db, candidate.id)
    catalog = _catalog_payload(track, requirement)
    if active and not any(item["key"] == active.mission_key for item in catalog):
        template = mission_template(active.mission_key)
        if template:
            catalog.append({
                **template,
                "track_label": TRACK_LABELS.get(template["track"], template["track"]),
                "claim_locked": False,
            })
    completed_count = db.query(func.count(CareerMissionAssignment.id)).filter(
        CareerMissionAssignment.candidate_id == candidate.id,
        CareerMissionAssignment.status == "completed",
    ).scalar() or 0
    return {
        "track": track,
        "track_label": TRACK_LABELS.get(track, track.replace("_", " ").title()),
        "plan_id": plan.id if plan else None,
        "plan_role": plan.target_role_label if plan else None,
        "active_mission": _assignment_payload(db, active) if active else None,
        "mission_catalog": catalog,
        "review_requirement": requirement,
        "proof_summary": {"completed_missions": int(completed_count)},
    }


def claim_mission(db: Session, candidate: Candidate, mission_key: str) -> dict[str, Any]:
    template = mission_template(mission_key)
    if not template:
        raise ValueError("That Career Mission is not available")
    track, plan = _candidate_track(db, candidate)
    if template["track"] != track:
        raise ValueError("Choose a mission from your recommended track so it can strengthen your current roadmap")
    # Serialize competing claim attempts for this candidate.  The matching
    # partial unique index remains the final database-level guard in Postgres.
    db.query(Candidate.id).filter(Candidate.id == candidate.id).with_for_update().one()
    active = db.query(CareerMissionAssignment.id).filter(
        CareerMissionAssignment.candidate_id == candidate.id,
        CareerMissionAssignment.status.in_(ACTIVE_MISSION_STATUSES),
    ).first()
    if active:
        raise ValueError("Finish or revise your active mission before claiming another one")
    requirement = _review_requirement(db, candidate.id)
    if not requirement["unlocked"]:
        raise ValueError(f"Give {requirement['remaining']} more thoughtful peer review(s) to unlock your next mission")
    started_at = _utc_now()
    row = CareerMissionAssignment(
        candidate_id=candidate.id,
        plan_id=plan.id if plan else None,
        mission_key=template["key"],
        track=template["track"],
        title=template["title"],
        competency=template["competency"],
        duration_days=int(template["duration_days"]),
        status="in_progress",
        instructions_json=_dumps({"summary": template["summary"], "steps": template["instructions"]}),
        contract_json=_dumps(template["contract"]),
        started_at=started_at,
        due_at=started_at + timedelta(days=int(template["duration_days"])),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _assignment_payload(db, row)


def submit_mission(
    db: Session,
    candidate: Candidate,
    assignment_id: int,
    request: MissionSubmissionRequest,
) -> dict[str, Any]:
    assignment = db.query(CareerMissionAssignment).filter(
        CareerMissionAssignment.id == assignment_id,
        CareerMissionAssignment.candidate_id == candidate.id,
    ).first()
    if not assignment:
        raise LookupError("Career Mission not found")
    contract = _loads(assignment.contract_json, {})
    values = request.model_dump()
    verification = verify_submission_contract(contract, values)
    row = _assignment_submission(db, assignment.id)
    if row is None:
        row = CareerMissionSubmission(assignment_id=assignment.id, candidate_id=candidate.id)
        db.add(row)
    row.repository_url = values["repository_url"]
    row.commit_sha = values["commit_sha"]
    row.deployment_url = values["deployment_url"] or None
    row.demo_url = values["demo_url"] or None
    row.reflection = values["reflection"]
    row.declared_files_json = _dumps(values["declared_files"])
    row.verification_state = verification["state"]
    row.verification_json = _dumps(verification)
    row.is_public = bool(values["is_public"])
    row.submitted_at = _utc_now()
    assignment.status = "completed" if verification["state"] == "evidence_ready" else "in_progress"
    assignment.submitted_at = row.submitted_at if assignment.status == "completed" else None
    db.commit()
    db.refresh(assignment)
    return _assignment_payload(db, assignment)


def _review_payload(row: CareerMissionPeerReview, reviewer_name: str) -> dict[str, Any]:
    return {
        "id": row.id,
        "reviewer_name": reviewer_name,
        "signal": row.signal,
        "comment": row.comment,
        "is_qualified": bool(row.is_qualified),
        "created_at": _iso(row.created_at),
        "updated_at": _iso(row.updated_at),
    }


def mission_gallery(db: Session, viewer: Candidate, mission_key: str) -> dict[str, Any]:
    template = mission_template(mission_key)
    if not template:
        raise LookupError("Career Mission not found")
    counts = db.query(
        CareerMissionPeerReview.submission_id.label("submission_id"),
        func.count(CareerMissionPeerReview.id).label("review_count"),
        func.sum(case((CareerMissionPeerReview.signal.in_(("working", "impressive", "helpful")), 1), else_=0)).label("positive_count"),
    ).group_by(CareerMissionPeerReview.submission_id).subquery()
    rows = db.query(
        CareerMissionSubmission,
        CareerMissionAssignment,
        Candidate.name.label("author_name"),
        func.coalesce(counts.c.review_count, 0).label("review_count"),
        func.coalesce(counts.c.positive_count, 0).label("positive_count"),
    ).join(CareerMissionAssignment, CareerMissionAssignment.id == CareerMissionSubmission.assignment_id).join(
        Candidate, Candidate.id == CareerMissionSubmission.candidate_id
    ).outerjoin(counts, counts.c.submission_id == CareerMissionSubmission.id).filter(
        CareerMissionAssignment.mission_key == mission_key,
        CareerMissionSubmission.verification_state == "evidence_ready",
        or_(CareerMissionSubmission.is_public.is_(True), CareerMissionSubmission.candidate_id == viewer.id),
    ).order_by(CareerMissionSubmission.submitted_at.desc(), CareerMissionSubmission.id.desc()).limit(40).all()
    submission_ids = [submission.id for submission, *_ in rows]
    review_rows = []
    if submission_ids:
        review_rows = db.query(CareerMissionPeerReview, Candidate.name).join(
            Candidate, Candidate.id == CareerMissionPeerReview.reviewer_id
        ).filter(CareerMissionPeerReview.submission_id.in_(submission_ids)).order_by(
            CareerMissionPeerReview.created_at.desc(), CareerMissionPeerReview.id.desc()
        ).all()
    reviews_by_submission: dict[int, list[dict[str, Any]]] = {}
    for review, reviewer_name in review_rows:
        if len(reviews_by_submission.setdefault(review.submission_id, [])) < 3:
            reviews_by_submission[review.submission_id].append(_review_payload(review, reviewer_name))
    return {
        "mission": {"key": template["key"], "title": template["title"], "track": template["track"]},
        "submissions": [
            {
                **(_submission_payload(submission) or {}),
                "assignment_id": assignment.id,
                "author_name": author_name,
                "is_owner": submission.candidate_id == viewer.id,
                "review_count": int(review_count),
                "positive_count": int(positive_count),
                "reviews": reviews_by_submission.get(submission.id, []),
            }
            for submission, assignment, author_name, review_count, positive_count in rows
        ],
    }


def add_peer_review(
    db: Session,
    reviewer: Candidate,
    submission_id: int,
    request: MissionPeerReviewRequest,
) -> dict[str, Any]:
    # Keep the write rule identical to the gallery rule.  Otherwise a
    # collaborator can submit incomplete public evidence, share its ID, and
    # manufacture the qualified-review credits used by the next-mission gate.
    submission = db.query(CareerMissionSubmission).filter(
        CareerMissionSubmission.id == submission_id,
        CareerMissionSubmission.is_public.is_(True),
        CareerMissionSubmission.verification_state == "evidence_ready",
    ).first()
    if not submission:
        raise LookupError("Public delivery-complete mission submission not found")
    if submission.candidate_id == reviewer.id:
        raise ValueError("You cannot review your own mission submission")
    existing = db.query(CareerMissionPeerReview).filter(
        CareerMissionPeerReview.submission_id == submission.id,
        CareerMissionPeerReview.reviewer_id == reviewer.id,
    ).first()
    if existing is None:
        existing = CareerMissionPeerReview(submission_id=submission.id, reviewer_id=reviewer.id)
        db.add(existing)
    existing.signal = request.signal
    existing.comment = request.comment
    # A short reaction is welcome but does not unlock more missions.  This makes
    # participation depend on specific feedback rather than friend-vote volume.
    existing.is_qualified = len(request.comment.strip()) >= 60
    db.commit()
    db.refresh(existing)
    return _review_payload(existing, reviewer.name)


def _career_card_leetcode_signal(db: Session, candidate_id: int) -> dict[str, Any] | None:
    """Expose a labelled public-practice snapshot for a portfolio card.

    The Career Mission commit remains runnable even before the LeetCode module
    is introduced in another branch or migration.  Unverified data is allowed
    only as a visibly pending *supporting* signal here; Readiness continues to
    use verified evidence exclusively.
    """
    try:
        from backend.career.leetcode_models import CandidateLeetCodeProfile, LeetCodeProfileSnapshot

        table_names = set(inspect(db.bind).get_table_names())
        if not {"candidate_leetcode_profiles", "leetcode_profile_snapshots"}.issubset(table_names):
            return None
        profile = db.query(CandidateLeetCodeProfile).filter(
            CandidateLeetCodeProfile.candidate_id == candidate_id,
        ).first()
        if not profile:
            return None
        snapshot = db.query(LeetCodeProfileSnapshot).filter(
            LeetCodeProfileSnapshot.profile_id == profile.id,
        ).order_by(LeetCodeProfileSnapshot.generated_at.desc(), LeetCodeProfileSnapshot.id.desc()).first()
        if not snapshot:
            return None
        return {
            "total_solved": int(snapshot.total_solved or 0),
            "profile_score": float(snapshot.profile_score or 0),
            "verified": bool(profile.is_verified),
        }
    except ImportError:
        return None


def career_proof_card(db: Session, candidate: Candidate) -> dict[str, Any]:
    settings = db.query(CareerProofProfile).filter(CareerProofProfile.candidate_id == candidate.id).first()
    plan = _active_plan(db, candidate.id)
    active_assignment = db.query(CareerMissionAssignment).filter(
        CareerMissionAssignment.candidate_id == candidate.id,
        CareerMissionAssignment.status.in_(ACTIVE_MISSION_STATUSES),
    ).order_by(CareerMissionAssignment.due_at.asc(), CareerMissionAssignment.id.desc()).first()
    review_counts = db.query(
        CareerMissionPeerReview.submission_id.label("submission_id"),
        func.count(CareerMissionPeerReview.id).label("review_count"),
    ).group_by(CareerMissionPeerReview.submission_id).subquery()
    proof_rows = db.query(CareerMissionAssignment, CareerMissionSubmission, func.coalesce(review_counts.c.review_count, 0).label("review_count")).join(
        CareerMissionSubmission, CareerMissionSubmission.assignment_id == CareerMissionAssignment.id
    ).outerjoin(review_counts, review_counts.c.submission_id == CareerMissionSubmission.id).filter(
        CareerMissionAssignment.candidate_id == candidate.id,
        CareerMissionSubmission.verification_state == "evidence_ready",
    ).order_by(CareerMissionSubmission.submitted_at.desc(), CareerMissionSubmission.id.desc()).limit(12).all()
    milestones = []
    if plan:
        milestones = db.query(CareerPlanMilestone).filter(
            CareerPlanMilestone.plan_id == plan.id,
            CareerPlanMilestone.status == "completed",
        ).order_by(CareerPlanMilestone.position.asc(), CareerPlanMilestone.id.asc()).limit(12).all()
    received_reviews = sum(int(count or 0) for _, _, count in proof_rows)
    return {
        "identity": {
            "name": candidate.name,
            "target_role": plan.target_role_label if plan else None,
            "track": normalize_track(plan.target_role_key) if plan else None,
        },
        "settings": {
            "headline": settings.headline if settings else "",
            "is_public": bool(settings.is_public) if settings else False,
            "sharing_note": "Public sharing is a profile preference only in this prototype; a public recruiter route is intentionally not exposed yet.",
        },
        "signals": {
            "completed_missions": len(proof_rows),
            "peer_reviews_received": received_reviews,
            "completed_roadmap_milestones": len(milestones),
            "leetcode": _career_card_leetcode_signal(db, candidate.id),
        },
        # A Career Card is a portfolio story rather than a scorecard. Include
        # the one active delivery separately so it can show current momentum
        # without treating unfinished work as completed proof.
        "active_mission": _assignment_payload(db, active_assignment) if active_assignment else None,
        "proofs": [
            {
                "assignment_id": assignment.id,
                "mission_key": assignment.mission_key,
                "title": assignment.title,
                "competency": assignment.competency,
                "completed_at": _iso(assignment.submitted_at),
                "review_count": int(review_count),
                "submission": _submission_payload(submission),
            }
            for assignment, submission, review_count in proof_rows
        ],
        "roadmap_milestones": [
            {"id": row.id, "title": row.title, "phase": row.phase, "completed_at": _iso(row.updated_at)}
            for row in milestones
        ],
    }


def update_career_proof_settings(db: Session, candidate: Candidate, request: CareerProofSettingsUpdate) -> dict[str, Any]:
    settings = db.query(CareerProofProfile).filter(CareerProofProfile.candidate_id == candidate.id).first()
    if settings is None:
        settings = CareerProofProfile(candidate_id=candidate.id)
        db.add(settings)
    settings.headline = request.headline
    settings.is_public = request.is_public
    db.commit()
    return career_proof_card(db, candidate)
