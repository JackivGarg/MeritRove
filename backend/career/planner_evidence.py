"""Small, read-only projection of first-party Career activity for the roadmap.

These signals are deliberately narrower than readiness scores: verification of a
profile or a completed delivery contract is not an assessment of every skill.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.orm import Session

def _no_connected_evidence(_db: Session, _candidate_id: int) -> dict[str, Any]:
    return {}


try:
    from backend.career.github_review_service import get_verified_readiness_evidence as github_evidence
except ModuleNotFoundError as exc:
    if exc.name != "backend.career.github_review_service":
        raise
    github_evidence = _no_connected_evidence

try:
    from backend.career.leetcode_review_service import get_verified_readiness_evidence as leetcode_evidence
except ModuleNotFoundError as exc:
    if exc.name != "backend.career.leetcode_review_service":
        raise
    leetcode_evidence = _no_connected_evidence
from backend.career.mission_models import CareerMissionAssignment, CareerMissionSubmission
from backend.models import DsaAttempt, InterviewSession, ResumeReview


MISSION_CRITERIA: dict[str, tuple[str, ...]] = {
    "backend-api-sprint": ("apis", "reliability"),
    "backend-reliability-sprint": ("reliability",),
    "backend-workflow-clone": ("apis", "data"),
    "backend-integration-sprint": ("apis", "reliability"),
    "data-decision-brief": ("sql", "analysis", "visualisation"),
    "data-pipeline-debug": ("sql", "analysis"),
    "data-dashboard-clone": ("analysis", "visualisation"),
    "data-metric-api": ("sql", "analysis"),
    "ml-evaluation-demo": ("ml", "data"),
    "ml-inference-api": ("deployment",),
    "ml-evaluation-debug": ("ml", "data"),
}


def _json_object(raw: str | None) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def collect_planner_evidence(db: Session, candidate_id: int) -> list[dict[str, Any]]:
    """Return bounded, source-linked signals; do not write readiness snapshots."""
    tables = set(inspect(db.bind).get_table_names())
    signals: list[dict[str, Any]] = []

    if {"candidate_leetcode_profiles", "leetcode_profile_snapshots"} <= tables:
        value = leetcode_evidence(db, candidate_id)
        if value.get("verified") and value.get("snapshot_id"):
            signals.append({
                "id": f"leetcode:{value['snapshot_id']}",
                "kind": "practice",
                "label": "Verified LeetCode practice",
                "detail": f"{value.get('total_solved', 0)} solved problems; activity is not proof of role-specific engineering.",
                "observed_at": value.get("last_synced_at"),
                "role_key": None,
                "criterion_keys": [],
            })

    if {"candidate_github_profiles", "github_profile_snapshots"} <= tables:
        value = github_evidence(db, candidate_id)
        if value.get("verified") and value.get("snapshot_id"):
            signals.append({
                "id": f"github:{value['snapshot_id']}",
                "kind": "portfolio",
                "label": "Verified public GitHub profile",
                "detail": "A public portfolio exists; project quality and personal contribution still need assessment.",
                "observed_at": value.get("last_synced_at"),
                "role_key": None,
                "criterion_keys": ["evidence"],
            })

    if {"career_mission_assignments", "career_mission_submissions"} <= tables:
        rows = db.query(CareerMissionAssignment, CareerMissionSubmission).join(
            CareerMissionSubmission,
            CareerMissionSubmission.assignment_id == CareerMissionAssignment.id,
        ).filter(
            CareerMissionAssignment.candidate_id == candidate_id,
            CareerMissionSubmission.candidate_id == candidate_id,
            CareerMissionSubmission.verification_state == "evidence_ready",
        ).order_by(CareerMissionSubmission.submitted_at.desc()).limit(12).all()
        for assignment, submission in rows:
            signals.append({
                "id": f"mission:{submission.id}",
                "kind": "submitted_work",
                "label": assignment.title,
                "detail": "Delivery contract checked; technical quality is not independently assessed yet.",
                "observed_at": submission.submitted_at.isoformat() if submission.submitted_at else None,
                "role_key": assignment.track,
                "criterion_keys": list(MISSION_CRITERIA.get(assignment.mission_key, ())),
            })

    if {"interview_sessions", "dsa_attempts"} <= tables:
        attempts = db.query(DsaAttempt).join(InterviewSession, DsaAttempt.session_id == InterviewSession.id).filter(
            InterviewSession.candidate_id == candidate_id,
            InterviewSession.status == "completed",
            DsaAttempt.status == "submitted",
        ).order_by(DsaAttempt.created_at.desc()).limit(12).all()
        for attempt in attempts:
            result = _json_object(attempt.last_result_json)
            if result.get("all_passed") is True:
                signals.append({
                    "id": f"dsa:{attempt.id}",
                    "kind": "assessed_practice",
                    "label": "DSA exercise passed its test cases",
                    "detail": "Shows performance on this exercise, not general software-engineering proficiency.",
                    "observed_at": attempt.created_at.isoformat() if attempt.created_at else None,
                    "role_key": "backend_developer",
                    "criterion_keys": ["programming"],
                })

    if "resume_reviews" in tables:
        review = db.query(ResumeReview).filter(ResumeReview.candidate_id == candidate_id).order_by(
            ResumeReview.created_at.desc(), ResumeReview.id.desc()
        ).first()
        if review:
            signals.append({
                "id": f"resume:{review.id}",
                "kind": "presentation_review",
                "label": "Resume reviewed",
                "detail": "Resume feedback can improve presentation; it does not validate every listed skill.",
                "observed_at": review.created_at.isoformat() if review.created_at else None,
                "role_key": None,
                "criterion_keys": [],
            })
    return signals
