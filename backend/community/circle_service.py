"""Authorization, eligibility, and response helpers for Community Circles."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

from fastapi import HTTPException
from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.career.leetcode_models import CandidateLeetCodeProfile, LeetCodeProfileSnapshot
from backend.community.models import (
    CommunityCircle,
    CommunityCircleInvitation,
    CommunityCircleMembership,
    CommunityCircleMessage,
)
from backend.models import Candidate
from backend.readiness.models import PlacementReadinessSnapshot


def loads(raw: str | None, fallback: Any) -> Any:
    try:
        return json.loads(raw) if raw else fallback
    except (TypeError, ValueError):
        return fallback


def circle_requirements(circle: CommunityCircle) -> dict[str, Any]:
    raw = loads(circle.requirements_json, {})
    if not isinstance(raw, dict):
        raw = {}
    return {
        "target_roles": [str(value).strip() for value in raw.get("target_roles", []) if str(value).strip()][:6],
        "skills": [str(value).strip() for value in raw.get("skills", []) if str(value).strip()][:10],
        "degrees": [str(value).strip() for value in raw.get("degrees", []) if str(value).strip()][:6],
        "min_graduation_year": _integer_or_none(raw.get("min_graduation_year")),
        "max_graduation_year": _integer_or_none(raw.get("max_graduation_year")),
        "min_readiness_score": _number_or_none(raw.get("min_readiness_score")),
        "min_leetcode_score": _number_or_none(raw.get("min_leetcode_score")),
        "min_leetcode_solved": _integer_or_none(raw.get("min_leetcode_solved")),
        "min_github_score": _number_or_none(raw.get("min_github_score")),
        "min_github_repositories": _integer_or_none(raw.get("min_github_repositories")),
    }


def _integer_or_none(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _number_or_none(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


def _candidate_values(candidate: Candidate, field: str) -> list[str]:
    if field == "skills":
        return [_normalise(part) for part in re.split(r"[,;|\n]", candidate.skills or "") if part.strip()]
    if field == "target_roles":
        values = loads(candidate.target_roles_json, [])
        if not isinstance(values, list):
            values = []
        return [_normalise(str(part)) for part in values if str(part).strip()]
    if field == "degrees":
        return [_normalise(candidate.degree or "")] if candidate.degree else []
    return []


def _matches(required: str, candidates: Iterable[str]) -> bool:
    wanted = _normalise(required)
    return bool(wanted) and any(wanted in candidate or candidate in wanted for candidate in candidates if candidate)


def latest_readiness_score(db: Session, candidate_id: int) -> float | None:
    row = db.query(PlacementReadinessSnapshot.overall_score).filter(
        PlacementReadinessSnapshot.candidate_id == candidate_id,
    ).order_by(
        PlacementReadinessSnapshot.generated_at.desc(),
        PlacementReadinessSnapshot.id.desc(),
    ).first()
    return float(row[0]) if row and row[0] is not None else None


def latest_leetcode_stats(db: Session, candidate_id: int) -> dict[str, float | int | None]:
    """Return only verified public LeetCode evidence for Circle eligibility."""
    row = db.query(
        LeetCodeProfileSnapshot.profile_score,
        LeetCodeProfileSnapshot.total_solved,
    ).join(
        CandidateLeetCodeProfile,
        CandidateLeetCodeProfile.id == LeetCodeProfileSnapshot.profile_id,
    ).filter(
        LeetCodeProfileSnapshot.candidate_id == candidate_id,
        CandidateLeetCodeProfile.is_verified.is_(True),
    ).order_by(
        LeetCodeProfileSnapshot.generated_at.desc(),
        LeetCodeProfileSnapshot.id.desc(),
    ).first()
    if not row:
        return {"profile_score": None, "total_solved": None}
    return {
        "profile_score": float(row[0]) if row[0] is not None else None,
        "total_solved": int(row[1]) if row[1] is not None else None,
    }


def latest_github_stats(db: Session, candidate_id: int) -> dict[str, float | int | None]:
    """Return verified public GitHub evidence when the Career module is present.

    GitHub review is a newer optional module in this prototype.  Keeping this
    import and table check local lets circles continue working in older/local
    database snapshots while still using the exact score shown in Career.
    """
    try:
        from backend.career.github_models import CandidateGitHubProfile, GitHubProfileSnapshot
    except ImportError:
        return {"profile_score": None, "public_repositories": None}
    try:
        if not inspect(db.bind).has_table(CandidateGitHubProfile.__tablename__) or not inspect(db.bind).has_table(GitHubProfileSnapshot.__tablename__):
            return {"profile_score": None, "public_repositories": None}
        row = db.query(
            GitHubProfileSnapshot.profile_score,
            GitHubProfileSnapshot.public_repo_count,
        ).join(
            CandidateGitHubProfile,
            CandidateGitHubProfile.id == GitHubProfileSnapshot.profile_id,
        ).filter(
            GitHubProfileSnapshot.candidate_id == candidate_id,
            CandidateGitHubProfile.is_verified.is_(True),
        ).order_by(
            GitHubProfileSnapshot.generated_at.desc(),
            GitHubProfileSnapshot.id.desc(),
        ).first()
    except SQLAlchemyError:
        # A failed inspection/query leaves some database drivers in a failed
        # transaction. This is a read-only optional signal, so recover and
        # present it as unavailable rather than breaking circle discovery.
        db.rollback()
        return {"profile_score": None, "public_repositories": None}
    if not row:
        return {"profile_score": None, "public_repositories": None}
    return {
        "profile_score": float(row[0]) if row[0] is not None else None,
        "public_repositories": int(row[1]) if row[1] is not None else None,
    }


def evaluate_eligibility(
    db: Session,
    circle: CommunityCircle,
    candidate: Candidate,
    readiness_score: float | None = None,
    leetcode_stats: dict[str, float | int | None] | None = None,
    github_stats: dict[str, float | int | None] | None = None,
) -> dict[str, Any]:
    """Evaluate only explicit public-circle requirements; never infer eligibility."""
    requirements = circle_requirements(circle)
    reasons: list[str] = []
    missing_profile_fields: list[str] = []
    total_conditions = 0
    fulfilled_conditions = 0

    for role in requirements["target_roles"]:
        total_conditions += 1
        if not _matches(role, _candidate_values(candidate, "target_roles")):
            reasons.append(f"Add or choose the target role: {role}")
            missing_profile_fields.append("target roles")
        else:
            fulfilled_conditions += 1
    for skill in requirements["skills"]:
        total_conditions += 1
        if not _matches(skill, _candidate_values(candidate, "skills")):
            reasons.append(f"Add the required skill: {skill}")
            missing_profile_fields.append("skills")
        else:
            fulfilled_conditions += 1
    for degree in requirements["degrees"]:
        total_conditions += 1
        if not _matches(degree, _candidate_values(candidate, "degrees")):
            reasons.append(f"This circle is for {degree} students")
            missing_profile_fields.append("degree")
        else:
            fulfilled_conditions += 1

    graduation_year = candidate.graduation_year
    minimum_year = requirements["min_graduation_year"]
    maximum_year = requirements["max_graduation_year"]
    if minimum_year is not None:
        total_conditions += 1
    if minimum_year is not None and (graduation_year is None or graduation_year < minimum_year):
        reasons.append(f"Graduation year must be {minimum_year} or later")
        if graduation_year is None:
            missing_profile_fields.append("graduation year")
    elif minimum_year is not None:
        fulfilled_conditions += 1
    if maximum_year is not None:
        total_conditions += 1
    if maximum_year is not None and (graduation_year is None or graduation_year > maximum_year):
        reasons.append(f"Graduation year must be {maximum_year} or earlier")
        if graduation_year is None:
            missing_profile_fields.append("graduation year")
    elif maximum_year is not None:
        fulfilled_conditions += 1

    minimum_readiness = requirements["min_readiness_score"]
    score = readiness_score
    if minimum_readiness is not None and score is None:
        score = latest_readiness_score(db, candidate.id)
    if minimum_readiness is not None:
        total_conditions += 1
    if minimum_readiness is not None and (score is None or score < minimum_readiness):
        reasons.append(
            f"Placement readiness score must be {minimum_readiness:g} or higher"
            if score is None
            else f"Current readiness is {score:g}; this circle requires {minimum_readiness:g}"
        )
        if score is None:
            missing_profile_fields.append("placement readiness")
    elif minimum_readiness is not None:
        fulfilled_conditions += 1

    minimum_leetcode_score = requirements["min_leetcode_score"]
    minimum_leetcode_solved = requirements["min_leetcode_solved"]
    if leetcode_stats is None and (minimum_leetcode_score is not None or minimum_leetcode_solved is not None):
        leetcode = latest_leetcode_stats(db, candidate.id)
    else:
        leetcode = leetcode_stats or {}
    leetcode_score = leetcode.get("profile_score")
    leetcode_solved = leetcode.get("total_solved")
    if minimum_leetcode_score is not None:
        total_conditions += 1
    if minimum_leetcode_score is not None and (leetcode_score is None or leetcode_score < minimum_leetcode_score):
        reasons.append(
            f"Connect and verify your LeetCode profile in Career; this circle requires a score of {minimum_leetcode_score:g}+"
            if leetcode_score is None
            else f"Current LeetCode score is {leetcode_score:g}; this circle requires {minimum_leetcode_score:g}+"
        )
        if leetcode_score is None:
            missing_profile_fields.append("verified LeetCode profile")
    elif minimum_leetcode_score is not None:
        fulfilled_conditions += 1

    minimum_leetcode_solved = requirements["min_leetcode_solved"]
    if minimum_leetcode_solved is not None:
        total_conditions += 1
    if minimum_leetcode_solved is not None and (leetcode_solved is None or leetcode_solved < minimum_leetcode_solved):
        reasons.append(
            f"Connect and verify your LeetCode profile in Career; this circle requires {minimum_leetcode_solved}+ solved problems"
            if leetcode_solved is None
            else f"Current LeetCode total is {leetcode_solved}; this circle requires {minimum_leetcode_solved}+ solved problems"
        )
        if leetcode_solved is None:
            missing_profile_fields.append("verified LeetCode profile")
    elif minimum_leetcode_solved is not None:
        fulfilled_conditions += 1

    minimum_github_score = requirements["min_github_score"]
    minimum_github_repositories = requirements["min_github_repositories"]
    if github_stats is None and (minimum_github_score is not None or minimum_github_repositories is not None):
        github = latest_github_stats(db, candidate.id)
    else:
        github = github_stats or {}
    github_score = github.get("profile_score")
    github_repositories = github.get("public_repositories")
    if minimum_github_score is not None:
        total_conditions += 1
    if minimum_github_score is not None and (github_score is None or github_score < minimum_github_score):
        reasons.append(
            f"Connect and verify your GitHub profile in Career; this circle requires a score of {minimum_github_score:g}+"
            if github_score is None
            else f"Current GitHub score is {github_score:g}; this circle requires {minimum_github_score:g}+"
        )
        if github_score is None:
            missing_profile_fields.append("verified GitHub profile")
    elif minimum_github_score is not None:
        fulfilled_conditions += 1
    if minimum_github_repositories is not None:
        total_conditions += 1
    if minimum_github_repositories is not None and (github_repositories is None or github_repositories < minimum_github_repositories):
        reasons.append(
            f"Connect and verify your GitHub profile in Career; this circle requires {minimum_github_repositories}+ public repositories"
            if github_repositories is None
            else f"Current GitHub portfolio has {github_repositories} public repositories; this circle requires {minimum_github_repositories}+"
        )
        if github_repositories is None:
            missing_profile_fields.append("verified GitHub profile")
    elif minimum_github_repositories is not None:
        fulfilled_conditions += 1

    return {
        "eligible": not reasons,
        "reasons": reasons,
        "missing_profile_fields": sorted(set(missing_profile_fields)),
        "match_percent": round((fulfilled_conditions / total_conditions) * 100) if total_conditions else 100,
        "fulfilled_conditions": fulfilled_conditions,
        "total_conditions": total_conditions,
        "readiness_score": score,
        "leetcode_profile_score": leetcode_score,
        "leetcode_total_solved": leetcode_solved,
        "github_profile_score": github_score,
        "github_public_repositories": github_repositories,
        "requirements": requirements,
    }


def requirement_labels(requirements: dict[str, Any]) -> list[str]:
    labels: list[str] = []
    labels.extend(f"Role: {value}" for value in requirements["target_roles"])
    labels.extend(f"Skill: {value}" for value in requirements["skills"])
    labels.extend(f"Degree: {value}" for value in requirements["degrees"])
    if requirements["min_graduation_year"] is not None or requirements["max_graduation_year"] is not None:
        lower = requirements["min_graduation_year"]
        upper = requirements["max_graduation_year"]
        labels.append(f"Graduating {lower or 'any year'}–{upper or 'later'}")
    if requirements["min_readiness_score"] is not None:
        labels.append(f"Readiness {requirements['min_readiness_score']:g}+")
    if requirements["min_leetcode_score"] is not None:
        labels.append(f"LeetCode score {requirements['min_leetcode_score']:g}+")
    if requirements["min_leetcode_solved"] is not None:
        labels.append(f"LeetCode solved {requirements['min_leetcode_solved']}+")
    if requirements["min_github_score"] is not None:
        labels.append(f"GitHub score {requirements['min_github_score']:g}+")
    if requirements["min_github_repositories"] is not None:
        labels.append(f"GitHub repositories {requirements['min_github_repositories']}+")
    return labels


def get_circle_or_404(db: Session, circle_id: int) -> CommunityCircle:
    circle = db.query(CommunityCircle).filter(
        CommunityCircle.id == circle_id,
        CommunityCircle.is_active.is_(True),
    ).first()
    if not circle:
        raise HTTPException(status_code=404, detail="Circle not found")
    return circle


def membership_for(db: Session, circle_id: int, candidate_id: int) -> CommunityCircleMembership | None:
    return db.query(CommunityCircleMembership).filter(
        CommunityCircleMembership.circle_id == circle_id,
        CommunityCircleMembership.candidate_id == candidate_id,
    ).first()


def pending_invitation_for(db: Session, circle_id: int, candidate_id: int) -> CommunityCircleInvitation | None:
    return db.query(CommunityCircleInvitation).filter(
        CommunityCircleInvitation.circle_id == circle_id,
        CommunityCircleInvitation.invited_candidate_id == candidate_id,
        CommunityCircleInvitation.status == "pending",
    ).first()


def require_owner(db: Session, circle: CommunityCircle, candidate_id: int) -> CommunityCircleMembership:
    membership = membership_for(db, circle.id, candidate_id)
    if not membership or membership.member_role != "owner" or circle.owner_id != candidate_id:
        raise HTTPException(status_code=403, detail="Only the circle creator can manage members")
    return membership


def require_member(db: Session, circle_id: int, candidate_id: int) -> CommunityCircleMembership:
    membership = membership_for(db, circle_id, candidate_id)
    if not membership:
        raise HTTPException(status_code=403, detail="Join this circle before collaborating")
    return membership


def require_circle_visibility(db: Session, circle: CommunityCircle, candidate_id: int) -> tuple[CommunityCircleMembership | None, CommunityCircleInvitation | None]:
    membership = membership_for(db, circle.id, candidate_id)
    invitation = pending_invitation_for(db, circle.id, candidate_id)
    if circle.visibility == "private" and not membership and not invitation:
        # A private group should not reveal that it exists to unrelated users.
        raise HTTPException(status_code=404, detail="Circle not found")
    return membership, invitation


def member_payload(candidate: Candidate, membership: CommunityCircleMembership) -> dict[str, Any]:
    return {
        "candidate_id": candidate.id,
        "name": candidate.name,
        "member_role": membership.member_role,
        "joined_at": membership.joined_at.isoformat(),
    }


def message_payload(message: CommunityCircleMessage, author: Candidate, viewer_id: int) -> dict[str, Any]:
    return {
        "id": message.id,
        "circle_id": message.circle_id,
        "author_id": message.author_id,
        "author_name": author.name,
        "body": message.body,
        "created_at": message.created_at.isoformat(),
        "updated_at": message.updated_at.isoformat(),
        "is_owner": message.author_id == viewer_id,
    }


def circle_payload(
    db: Session,
    circle: CommunityCircle,
    viewer: Candidate,
    *,
    membership: CommunityCircleMembership | None = None,
    invitation: CommunityCircleInvitation | None = None,
    membership_resolved: bool = False,
    invitation_resolved: bool = False,
    member_role: str | None = None,
    invited: bool | None = None,
    member_count: int | None = None,
    owner_name: str | None = None,
    readiness_score: float | None = None,
    leetcode_stats: dict[str, float | int | None] | None = None,
    github_stats: dict[str, float | int | None] | None = None,
) -> dict[str, Any]:
    if not membership_resolved and membership is None:
        membership = membership_for(db, circle.id, viewer.id)
    if not invitation_resolved and invitation is None:
        invitation = pending_invitation_for(db, circle.id, viewer.id)
    resolved_member_role = membership.member_role if membership is not None else member_role
    resolved_invited = bool(invitation) if invitation is not None else bool(invited)
    eligibility = evaluate_eligibility(db, circle, viewer, readiness_score, leetcode_stats, github_stats)
    requirements = eligibility["requirements"]
    if member_count is None:
        member_count = db.query(CommunityCircleMembership).filter(
            CommunityCircleMembership.circle_id == circle.id,
        ).count()
    if owner_name is None:
        owner = db.query(Candidate).filter(Candidate.id == circle.owner_id).first()
        owner_name = owner.name if owner else "Circle creator"
    return {
        "id": circle.id,
        "name": circle.name,
        "motto": circle.motto,
        "description": circle.description,
        "visibility": circle.visibility,
        "owner_name": owner_name,
        "member_count": member_count,
        "created_at": circle.created_at.isoformat(),
        "requirements": requirements,
        "requirement_labels": requirement_labels(requirements),
        "eligibility": eligibility,
        "member_role": resolved_member_role,
        "is_owner": bool(resolved_member_role == "owner" and circle.owner_id == viewer.id),
        "invited": resolved_invited,
        "can_join": circle.visibility == "public" and not resolved_member_role and eligibility["eligible"],
        "can_leave": bool(resolved_member_role and resolved_member_role != "owner"),
        "can_collaborate": bool(resolved_member_role),
    }


def detail_payload(db: Session, circle: CommunityCircle, viewer: Candidate) -> dict[str, Any]:
    membership, invitation = require_circle_visibility(db, circle, viewer.id)
    payload = circle_payload(
        db,
        circle,
        viewer,
        membership=membership,
        invitation=invitation,
        membership_resolved=True,
        invitation_resolved=True,
    )
    if not membership:
        payload.update({"members": [], "messages": [], "can_manage_members": False})
        return payload

    rows = db.query(CommunityCircleMembership, Candidate).join(
        Candidate, Candidate.id == CommunityCircleMembership.candidate_id,
    ).filter(
        CommunityCircleMembership.circle_id == circle.id,
    ).order_by(
        CommunityCircleMembership.member_role.desc(),
        CommunityCircleMembership.joined_at.asc(),
    ).all()
    messages = db.query(CommunityCircleMessage, Candidate).join(
        Candidate, Candidate.id == CommunityCircleMessage.author_id,
    ).filter(
        CommunityCircleMessage.circle_id == circle.id,
        CommunityCircleMessage.status == "active",
    ).order_by(
        CommunityCircleMessage.created_at.asc(),
        CommunityCircleMessage.id.asc(),
    ).limit(100).all()
    payload.update({
        "members": [member_payload(candidate, member) for member, candidate in rows],
        "messages": [message_payload(message, author, viewer.id) for message, author in messages],
        "can_manage_members": membership.member_role == "owner" and circle.owner_id == viewer.id,
    })
    return payload
