"""Candidate-facing Community Circle routes."""

from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from backend.api.dependencies import get_current_user, get_db
from backend.community.circle_schemas import CircleCreate, CircleInvite, CircleMemberAdd, CircleMessageCreate
from backend.community.circle_service import (
    circle_payload,
    circle_requirements,
    detail_payload,
    evaluate_eligibility,
    get_circle_or_404,
    latest_github_stats,
    latest_leetcode_stats,
    latest_readiness_score,
    membership_for,
    pending_invitation_for,
    require_member,
    require_owner,
)
from backend.community.circle_vector_service import (
    queue_public_circle_index,
    rank_circles_by_relevance,
    semantic_circle_ids,
)
from backend.community.models import (
    CommunityCircle,
    CommunityCircleInvitation,
    CommunityCircleMembership,
    CommunityCircleMessage,
)
from backend.models import Candidate
from backend.platform.time import utc_now


router = APIRouter(prefix="/community/circles", tags=["Community Circles"])


def candidate_user(current_user) -> Candidate:
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Community circles are available to students")
    return user


def candidate_by_email(db: Session, email: str) -> Candidate:
    # Existing accounts store normalized candidate email addresses at signup.
    candidate = db.query(Candidate).filter(Candidate.email == email).first()
    if not candidate or candidate.role != "candidate":
        raise HTTPException(status_code=404, detail="No student account was found for that email")
    return candidate


@router.get("")
def list_circles(
    scope: Literal["all", "eligible", "ineligible", "joined", "owned", "invited"] = "all",
    visibility: Literal["all", "public", "private"] = "all",
    q: str = Query(default="", max_length=80),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    member_circle_ids = db.query(CommunityCircleMembership.circle_id).filter(
        CommunityCircleMembership.candidate_id == user.id,
    )
    invited_circle_ids = db.query(CommunityCircleInvitation.circle_id).filter(
        CommunityCircleInvitation.invited_candidate_id == user.id,
        CommunityCircleInvitation.status == "pending",
    )
    # Keep the catalog to one database query regardless of how many circles
    # are displayed. The previous implementation called membership, invitation,
    # member-count, and owner queries separately for every card.
    viewer_membership = aliased(CommunityCircleMembership)
    viewer_invitation = aliased(CommunityCircleInvitation)
    member_counts = db.query(
        CommunityCircleMembership.circle_id.label("circle_id"),
        func.count(CommunityCircleMembership.id).label("member_count"),
    ).group_by(CommunityCircleMembership.circle_id).subquery()
    query = db.query(
        CommunityCircle,
        Candidate.name.label("owner_name"),
        viewer_membership.member_role.label("viewer_member_role"),
        viewer_invitation.id.label("viewer_invitation_id"),
        func.coalesce(member_counts.c.member_count, 0).label("member_count"),
    ).outerjoin(
        Candidate,
        Candidate.id == CommunityCircle.owner_id,
    ).outerjoin(
        viewer_membership,
        and_(
            viewer_membership.circle_id == CommunityCircle.id,
            viewer_membership.candidate_id == user.id,
        ),
    ).outerjoin(
        viewer_invitation,
        and_(
            viewer_invitation.circle_id == CommunityCircle.id,
            viewer_invitation.invited_candidate_id == user.id,
            viewer_invitation.status == "pending",
        ),
    ).outerjoin(
        member_counts,
        member_counts.c.circle_id == CommunityCircle.id,
    ).filter(CommunityCircle.is_active.is_(True))

    if scope == "joined":
        query = query.filter(CommunityCircle.id.in_(member_circle_ids))
    elif scope == "owned":
        query = query.filter(CommunityCircle.owner_id == user.id)
    elif scope == "invited":
        query = query.filter(CommunityCircle.id.in_(invited_circle_ids))
    else:
        # Public circles are discoverable. Private circles are visible only to
        # their owner, members, or the invited student.
        query = query.filter(or_(
            CommunityCircle.visibility == "public",
            CommunityCircle.owner_id == user.id,
            CommunityCircle.id.in_(member_circle_ids),
            CommunityCircle.id.in_(invited_circle_ids),
        ))

    if visibility != "all":
        query = query.filter(CommunityCircle.visibility == visibility)
    rows = query.order_by(CommunityCircle.created_at.desc(), CommunityCircle.id.desc()).limit(100).all()
    requirements = [circle_requirements(circle) for circle, *_ in rows]
    requires_readiness = any(item["min_readiness_score"] is not None for item in requirements)
    requires_leetcode = any(
        item["min_leetcode_score"] is not None or item["min_leetcode_solved"] is not None
        for item in requirements
    )
    requires_github = any(
        item["min_github_score"] is not None or item["min_github_repositories"] is not None
        for item in requirements
    )
    readiness_score = latest_readiness_score(db, user.id) if requires_readiness else None
    leetcode_stats = latest_leetcode_stats(db, user.id) if requires_leetcode else {}
    github_stats = latest_github_stats(db, user.id) if requires_github else {}
    visible_rows: list[tuple[CommunityCircle, dict]] = []
    for circle, owner_name, member_role, invitation_id, member_count in rows:
        payload = circle_payload(
            db,
            circle,
            user,
            membership_resolved=True,
            invitation_resolved=True,
            member_role=member_role,
            invited=invitation_id is not None,
            member_count=int(member_count or 0),
            owner_name=owner_name,
            readiness_score=readiness_score,
            leetcode_stats=leetcode_stats,
            github_stats=github_stats,
        )
        if scope == "eligible" and (circle.visibility != "public" or not payload["eligibility"]["eligible"]):
            continue
        if scope == "ineligible" and (circle.visibility != "public" or payload["eligibility"]["eligible"]):
            continue
        visible_rows.append((circle, payload))

    cleaned_query = q.strip()
    if not cleaned_query:
        return {"circles": [payload for _, payload in visible_rows], "search": {"mode": "browse", "query": ""}}

    semantic_ids = semantic_circle_ids(cleaned_query, top_k=20)
    local_ids = rank_circles_by_relevance((circle for circle, _ in visible_rows), cleaned_query)
    payload_by_id = {circle.id: payload for circle, payload in visible_rows}
    ordered_ids: list[int] = []
    if semantic_ids:
        ordered_ids.extend(circle_id for circle_id in semantic_ids if circle_id in payload_by_id)
    ordered_ids.extend(circle_id for circle_id in local_ids if circle_id not in ordered_ids)
    circles = [payload_by_id[circle_id] for circle_id in ordered_ids]
    return {
        "circles": circles,
        "search": {
            "mode": "semantic" if semantic_ids else "relevance",
            "query": cleaned_query,
        },
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_circle(
    payload: CircleCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = CommunityCircle(
        owner_id=user.id,
        name=payload.name,
        motto=payload.motto,
        description=payload.description,
        visibility=payload.visibility,
        requirements_json=json.dumps(payload.requirements.model_dump(), ensure_ascii=False),
    )
    db.add(circle)
    db.flush()
    db.add(CommunityCircleMembership(
        circle_id=circle.id,
        candidate_id=user.id,
        member_role="owner",
        join_source="created",
    ))
    db.commit()
    db.refresh(circle)
    queue_public_circle_index(circle)
    return {"circle": detail_payload(db, circle, user)}


@router.get("/{circle_id}")
def circle_detail(
    circle_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    return {"circle": detail_payload(db, get_circle_or_404(db, circle_id), user)}


@router.post("/{circle_id}/membership", status_code=status.HTTP_201_CREATED)
def join_circle(
    circle_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    # Lock the circle while a join is checked and written. The unique
    # membership constraint is the final guard for simultaneous joins.
    circle = db.query(CommunityCircle).filter(
        CommunityCircle.id == circle_id,
        CommunityCircle.is_active.is_(True),
    ).with_for_update().first()
    if not circle:
        raise HTTPException(status_code=404, detail="Circle not found")
    if circle.visibility != "public":
        raise HTTPException(status_code=403, detail="Private circles can only be joined through an invitation")
    existing = membership_for(db, circle.id, user.id)
    if existing:
        return {"circle": detail_payload(db, circle, user), "joined": True}
    eligibility = evaluate_eligibility(db, circle, user)
    if not eligibility["eligible"]:
        raise HTTPException(status_code=403, detail="You do not currently meet this circle's eligibility conditions")
    db.add(CommunityCircleMembership(circle_id=circle.id, candidate_id=user.id, join_source="joined"))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return {"circle": detail_payload(db, circle, user), "joined": True}


@router.delete("/{circle_id}/membership")
def leave_circle(
    circle_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = get_circle_or_404(db, circle_id)
    membership = require_member(db, circle.id, user.id)
    if membership.member_role == "owner":
        raise HTTPException(status_code=409, detail="The circle creator cannot leave. Transfer ownership is not available yet.")
    db.delete(membership)
    db.commit()
    return {"left": True, "circle_id": circle.id}


@router.post("/{circle_id}/invitations", status_code=status.HTTP_201_CREATED)
def invite_to_private_circle(
    circle_id: int,
    payload: CircleInvite,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = get_circle_or_404(db, circle_id)
    require_owner(db, circle, user.id)
    if circle.visibility != "private":
        raise HTTPException(status_code=422, detail="Invitations are for private circles. Eligible students can join public circles directly.")
    candidate = candidate_by_email(db, payload.email)
    if candidate.id == user.id:
        raise HTTPException(status_code=422, detail="You are already the creator of this circle")
    if membership_for(db, circle.id, candidate.id):
        raise HTTPException(status_code=409, detail="This student is already a circle member")
    invitation = db.query(CommunityCircleInvitation).filter(
        CommunityCircleInvitation.circle_id == circle.id,
        CommunityCircleInvitation.invited_candidate_id == candidate.id,
    ).first()
    if invitation:
        invitation.invited_by_id = user.id
        invitation.status = "pending"
        invitation.updated_at = utc_now()
    else:
        invitation = CommunityCircleInvitation(
            circle_id=circle.id,
            invited_candidate_id=candidate.id,
            invited_by_id=user.id,
        )
        db.add(invitation)
    db.commit()
    return {"invited": True, "candidate_name": candidate.name}


@router.post("/{circle_id}/invitations/accept")
def accept_private_invitation(
    circle_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = get_circle_or_404(db, circle_id)
    if circle.visibility != "private":
        raise HTTPException(status_code=422, detail="Only private-circle invitations can be accepted")
    existing = membership_for(db, circle.id, user.id)
    if existing:
        return {"circle": detail_payload(db, circle, user), "joined": True}
    invitation = pending_invitation_for(db, circle.id, user.id)
    if not invitation:
        raise HTTPException(status_code=404, detail="A pending invitation was not found")
    db.add(CommunityCircleMembership(circle_id=circle.id, candidate_id=user.id, join_source="invited"))
    invitation.status = "accepted"
    invitation.updated_at = utc_now()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return {"circle": detail_payload(db, circle, user), "joined": True}


@router.post("/{circle_id}/members", status_code=status.HTTP_201_CREATED)
def add_circle_member(
    circle_id: int,
    payload: CircleMemberAdd,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = get_circle_or_404(db, circle_id)
    require_owner(db, circle, user.id)
    candidate = candidate_by_email(db, payload.email)
    if membership_for(db, circle.id, candidate.id):
        raise HTTPException(status_code=409, detail="This student is already a circle member")
    if circle.visibility == "public" and not evaluate_eligibility(db, circle, candidate)["eligible"]:
        raise HTTPException(status_code=422, detail="This student does not meet the public circle's conditions")
    db.add(CommunityCircleMembership(circle_id=circle.id, candidate_id=candidate.id, join_source="added"))
    invitation = db.query(CommunityCircleInvitation).filter(
        CommunityCircleInvitation.circle_id == circle.id,
        CommunityCircleInvitation.invited_candidate_id == candidate.id,
    ).first()
    if invitation:
        invitation.status = "accepted"
        invitation.updated_at = utc_now()
    db.commit()
    return {"added": True, "candidate_name": candidate.name, "circle": detail_payload(db, circle, user)}


@router.delete("/{circle_id}/members/{candidate_id}")
def remove_circle_member(
    circle_id: int,
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = get_circle_or_404(db, circle_id)
    require_owner(db, circle, user.id)
    membership = membership_for(db, circle.id, candidate_id)
    if not membership:
        raise HTTPException(status_code=404, detail="Circle member not found")
    if membership.member_role == "owner" or candidate_id == circle.owner_id:
        raise HTTPException(status_code=409, detail="The circle creator cannot be removed")
    db.delete(membership)
    db.commit()
    return {"removed": True, "candidate_id": candidate_id}


@router.post("/{circle_id}/messages", status_code=status.HTTP_201_CREATED)
def create_circle_message(
    circle_id: int,
    payload: CircleMessageCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = get_circle_or_404(db, circle_id)
    require_member(db, circle.id, user.id)
    message = CommunityCircleMessage(circle_id=circle.id, author_id=user.id, body=payload.body)
    db.add(message)
    db.commit()
    db.refresh(message)
    return {
        "message": {
            "id": message.id,
            "circle_id": message.circle_id,
            "author_id": user.id,
            "author_name": user.name,
            "body": message.body,
            "created_at": message.created_at.isoformat(),
            "updated_at": message.updated_at.isoformat(),
            "is_owner": True,
        }
    }


@router.delete("/{circle_id}/messages/{message_id}")
def delete_circle_message(
    circle_id: int,
    message_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user = candidate_user(current_user)
    circle = get_circle_or_404(db, circle_id)
    membership = require_member(db, circle.id, user.id)
    message = db.query(CommunityCircleMessage).filter(
        CommunityCircleMessage.id == message_id,
        CommunityCircleMessage.circle_id == circle.id,
        CommunityCircleMessage.status == "active",
    ).first()
    if not message:
        raise HTTPException(status_code=404, detail="Circle message not found")
    if message.author_id != user.id and membership.member_role != "owner":
        raise HTTPException(status_code=403, detail="Only the author or circle creator can remove this message")
    message.status = "deleted"
    message.updated_at = utc_now()
    db.commit()
    return {"deleted": True, "message_id": message.id}
