from __future__ import annotations

import json
import re
from typing import Any

from fastapi import HTTPException
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from backend.community.models import Community, CommunityBan, CommunityComment, CommunityMembership, CommunityPost, CommunityReaction
from backend.models import Candidate
from backend.platform.time import utc_now


def community_author_name(candidate: Candidate) -> str:
    """Return the public community identity without ever falling back to email."""
    name = (candidate.name or "").strip()
    return name or "Community member"


def get_active_community(db: Session, slug: str) -> Community:
    community = db.query(Community).filter(Community.slug == slug, Community.is_active.is_(True)).first()
    if not community:
        raise HTTPException(status_code=404, detail="Community not found")
    return community


def _community_summaries(db: Session, candidate_id: int, community_id: int | None = None) -> list[dict[str, Any]]:
    member_count = (
        select(func.count(CommunityMembership.id))
        .where(CommunityMembership.community_id == Community.id)
        .correlate(Community)
        .scalar_subquery()
    )
    post_count = (
        select(func.count(CommunityPost.id))
        .where(CommunityPost.community_id == Community.id, CommunityPost.status == "active")
        .correlate(Community)
        .scalar_subquery()
    )
    query = db.query(
        Community,
        member_count.label("member_count"),
        post_count.label("post_count"),
        CommunityMembership.member_role.label("member_role"),
    ).outerjoin(
        CommunityMembership,
        and_(
            CommunityMembership.community_id == Community.id,
            CommunityMembership.candidate_id == candidate_id,
        ),
    ).filter(Community.is_active.is_(True))
    if community_id is not None:
        query = query.filter(Community.id == community_id)
    rows = query.order_by(Community.name.asc()).all()
    return [
        {
            "id": community.id,
            "slug": community.slug,
            "name": community.name,
            "description": community.description,
            "category": community.category,
            "accent_color": community.accent_color,
            "member_count": int(member_count_value or 0),
            "post_count": int(post_count_value or 0),
            "joined": member_role is not None,
            "member_role": member_role,
        }
        for community, member_count_value, post_count_value, member_role in rows
    ]


def list_communities(db: Session, candidate_id: int) -> list[dict[str, Any]]:
    return _community_summaries(db, candidate_id)


def get_community_summary(db: Session, community: Community, candidate_id: int) -> dict[str, Any]:
    rows = _community_summaries(db, candidate_id, community_id=community.id)
    if not rows:
        raise HTTPException(status_code=404, detail="Community not found")
    return rows[0]


def _tags(value: str | None) -> list[str]:
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    return [str(tag) for tag in parsed if isinstance(tag, str)] if isinstance(parsed, list) else []


def _post_payloads(db: Session, posts: list[CommunityPost], candidate_id: int) -> list[dict[str, Any]]:
    post_ids = [row.id for row in posts]
    if not post_ids:
        return []
    # Aggregate all per-post decorations in one query. This avoids three
    # sequential database round trips (metadata, reactions, comments) every
    # time a Community page opens.
    reaction_summary = db.query(
        CommunityReaction.post_id.label("post_id"),
        func.coalesce(func.sum(case((CommunityReaction.reaction_type == "like", 1), else_=0)), 0).label("like_count"),
        func.coalesce(func.max(case((and_(CommunityReaction.candidate_id == candidate_id, CommunityReaction.reaction_type == "like"), 1), else_=0)), 0).label("liked"),
        func.coalesce(func.max(case((and_(CommunityReaction.candidate_id == candidate_id, CommunityReaction.reaction_type == "bookmark"), 1), else_=0)), 0).label("bookmarked"),
    ).filter(
        CommunityReaction.post_id.in_(post_ids),
    ).group_by(CommunityReaction.post_id).subquery()
    comment_summary = db.query(
        CommunityComment.post_id.label("post_id"),
        func.count(CommunityComment.id).label("comment_count"),
    ).filter(
        CommunityComment.post_id.in_(post_ids),
        CommunityComment.status == "active",
    ).group_by(CommunityComment.post_id).subquery()
    metadata = {
        row.post_id: row
        for row in db.query(
            CommunityPost.id.label("post_id"),
            Candidate.name.label("author_name"),
            Community.slug.label("community_slug"),
            Community.name.label("community_name"),
            Community.accent_color.label("community_accent_color"),
            CommunityMembership.id.label("membership_id"),
            func.coalesce(reaction_summary.c.like_count, 0).label("like_count"),
            func.coalesce(reaction_summary.c.liked, 0).label("liked"),
            func.coalesce(reaction_summary.c.bookmarked, 0).label("bookmarked"),
            func.coalesce(comment_summary.c.comment_count, 0).label("comment_count"),
        ).select_from(CommunityPost).join(
            Candidate, Candidate.id == CommunityPost.author_id,
        ).join(
            Community, Community.id == CommunityPost.community_id,
        ).outerjoin(
            CommunityMembership,
            and_(
                CommunityMembership.community_id == CommunityPost.community_id,
                CommunityMembership.candidate_id == candidate_id,
            ),
        ).outerjoin(
            reaction_summary,
            reaction_summary.c.post_id == CommunityPost.id,
        ).outerjoin(
            comment_summary,
            comment_summary.c.post_id == CommunityPost.id,
        ).filter(CommunityPost.id.in_(post_ids)).all()
    }
    return [
        {
            "id": row.id,
            "community_id": row.community_id,
            "community_slug": metadata[row.id].community_slug if row.id in metadata else None,
            "community_name": metadata[row.id].community_name if row.id in metadata else "Community",
            "community_accent_color": metadata[row.id].community_accent_color if row.id in metadata else "#0f8c68",
            "author_id": row.author_id,
            "author_name": ((metadata[row.id].author_name or "").strip() or "Community member") if row.id in metadata else "Community member",
            "title": row.title,
            "body": row.body,
            "tags": _tags(row.tags_json),
            "created_at": row.created_at.isoformat(),
            "updated_at": row.updated_at.isoformat(),
            "comment_count": int(metadata[row.id].comment_count) if row.id in metadata else 0,
            "like_count": int(metadata[row.id].like_count) if row.id in metadata else 0,
            "liked": bool(metadata[row.id].liked) if row.id in metadata else False,
            "bookmarked": bool(metadata[row.id].bookmarked) if row.id in metadata else False,
            "is_owner": row.author_id == candidate_id,
            "viewer_joined": bool(metadata[row.id].membership_id) if row.id in metadata else False,
        }
        for row in posts
    ]


def list_posts(
    db: Session,
    community: Community,
    candidate_id: int,
    *,
    limit: int,
    before_id: int | None = None,
    query: str = "",
    tag: str = "",
    sort: str = "recent",
) -> dict[str, Any]:
    rows = db.query(CommunityPost).filter(
        CommunityPost.community_id == community.id,
        CommunityPost.status == "active",
    )
    if before_id is not None:
        rows = rows.filter(CommunityPost.id < before_id)
    if query:
        pattern = f"%{query.strip()}%"
        rows = rows.filter(or_(CommunityPost.title.ilike(pattern), CommunityPost.body.ilike(pattern)))
    if tag:
        rows = rows.filter(CommunityPost.tags_json.ilike(f'%"{tag.strip().lower()}"%'))
    if sort == "popular":
        like_count = db.query(func.count(CommunityReaction.id)).filter(
            CommunityReaction.post_id == CommunityPost.id,
            CommunityReaction.reaction_type == "like",
        ).correlate(CommunityPost).scalar_subquery()
        comment_count = db.query(func.count(CommunityComment.id)).filter(
            CommunityComment.post_id == CommunityPost.id,
            CommunityComment.status == "active",
        ).correlate(CommunityPost).scalar_subquery()
        rows = rows.order_by((like_count * 2 + comment_count).desc(), CommunityPost.id.desc())
    else:
        rows = rows.order_by(CommunityPost.created_at.desc(), CommunityPost.id.desc())
    fetched = rows.limit(limit + 1).all()
    has_more = len(fetched) > limit
    posts = fetched[:limit]
    return {
        "posts": _post_payloads(db, posts, candidate_id),
        "next_cursor": posts[-1].id if sort == "recent" and has_more and posts else None,
    }


def get_post_payload(db: Session, post: CommunityPost, candidate_id: int) -> dict[str, Any]:
    return _post_payloads(db, [post], candidate_id)[0]


def list_bookmarked_posts(db: Session, candidate_id: int, *, limit: int = 30) -> list[dict[str, Any]]:
    posts = db.query(CommunityPost).join(
        CommunityReaction, CommunityReaction.post_id == CommunityPost.id,
    ).filter(
        CommunityReaction.candidate_id == candidate_id,
        CommunityReaction.reaction_type == "bookmark",
        CommunityPost.status == "active",
    ).order_by(CommunityReaction.created_at.desc(), CommunityPost.id.desc()).limit(limit).all()
    return _post_payloads(db, posts, candidate_id)


def _candidate_interest_terms(candidate: Candidate | None) -> set[str]:
    """Extract explicit profile interests; never infer them from private data."""
    if not candidate:
        return set()
    raw_roles = _tags(candidate.target_roles_json)
    source = " ".join([candidate.skills or "", candidate.experience or "", *raw_roles])
    terms = {term for term in re.findall(r"[a-z0-9+#]{3,}", source.casefold())}
    aliases = {
        "machine": {"ml", "ai", "learning", "model"},
        "learning": {"ml", "ai", "machine", "model"},
        "ml": {"ai", "machine", "learning", "model"},
        "frontend": {"react", "typescript", "web", "ui"},
        "backend": {"api", "python", "fastapi", "database"},
        "data": {"sql", "analytics", "ml"},
        "software": {"dsa", "leetcode", "coding"},
        "engineer": {"engineering", "projects", "portfolio"},
    }
    for term in tuple(terms):
        terms.update(aliases.get(term, set()))
    return terms


def _suggestion_score(post: CommunityPost, community: Community, interests: set[str]) -> float:
    if not interests:
        return 0.0
    title_terms = set(re.findall(r"[a-z0-9+#]{3,}", post.title.casefold()))
    body_terms = set(re.findall(r"[a-z0-9+#]{3,}", post.body.casefold()))
    tag_terms = set(_tags(post.tags_json))
    community_terms = set(re.findall(r"[a-z0-9+#]{3,}", f"{community.name} {community.category}".casefold()))
    return (
        len(interests & title_terms) * 4.0
        + len(interests & tag_terms) * 3.0
        + len(interests & community_terms) * 1.8
        + len(interests & body_terms) * 0.6
    )


def list_joined_feed(
    db: Session,
    candidate_id: int,
    *,
    limit: int,
    before_id: int | None = None,
) -> dict[str, Any]:
    """Return followed discussions, then useful public discovery suggestions.

    The feed deliberately prefers joined communities. Suggested posts only fill
    remaining room on the first page and use terms the student chose in their
    profile, making a fresh local account feel useful without pretending it is
    a full recommendation system.
    """
    rows = db.query(CommunityPost).join(
        CommunityMembership,
        and_(
            CommunityMembership.community_id == CommunityPost.community_id,
            CommunityMembership.candidate_id == candidate_id,
        ),
    ).join(
        Community,
        Community.id == CommunityPost.community_id,
    ).filter(
        Community.is_active.is_(True),
        CommunityPost.status == "active",
    )
    if before_id is not None:
        rows = rows.filter(CommunityPost.id < before_id)
    fetched = rows.order_by(CommunityPost.id.desc()).limit(limit + 1).all()
    has_more = len(fetched) > limit
    posts = fetched[:limit]
    payloads = _post_payloads(db, posts, candidate_id)
    for payload in payloads:
        payload["feed_reason"] = "following"

    if before_id is None and len(payloads) < limit:
        candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
        interests = _candidate_interest_terms(candidate)
        if interests:
            joined_community_ids = db.query(CommunityMembership.community_id).filter(
                CommunityMembership.candidate_id == candidate_id,
            )
            candidates = db.query(CommunityPost, Community).join(
                Community,
                Community.id == CommunityPost.community_id,
            ).filter(
                Community.is_active.is_(True),
                CommunityPost.status == "active",
                ~CommunityPost.community_id.in_(joined_community_ids),
            ).order_by(CommunityPost.id.desc()).limit(80).all()
            ranked = [
                (_suggestion_score(post, community, interests), post)
                for post, community in candidates
            ]
            ranked = [item for item in ranked if item[0] > 0]
            ranked.sort(key=lambda item: (-item[0], -item[1].id))
            remaining = max(0, limit - len(payloads))
            suggested_posts = [post for _, post in ranked[:remaining]]
            suggested_payloads = _post_payloads(db, suggested_posts, candidate_id)
            for payload in suggested_payloads:
                payload["feed_reason"] = "suggested"
            payloads.extend(suggested_payloads)

    return {
        "posts": payloads,
        "next_cursor": posts[-1].id if has_more and posts else None,
    }


def ensure_not_banned(db: Session, community_id: int, candidate_id: int) -> None:
    active_ban = db.query(CommunityBan).filter(
        CommunityBan.community_id == community_id,
        CommunityBan.candidate_id == candidate_id,
        or_(CommunityBan.expires_at.is_(None), CommunityBan.expires_at > utc_now()),
    ).first()
    if active_ban:
        raise HTTPException(status_code=403, detail="Your access to this community is suspended")


def require_membership(db: Session, community_id: int, candidate_id: int) -> CommunityMembership:
    ensure_not_banned(db, community_id, candidate_id)
    membership = db.query(CommunityMembership).filter(
        CommunityMembership.community_id == community_id,
        CommunityMembership.candidate_id == candidate_id,
    ).first()
    if not membership:
        raise HTTPException(status_code=403, detail="Join this community before contributing")
    return membership


def can_moderate(db: Session, community_id: int, candidate_id: int, platform_role: str) -> bool:
    if platform_role == "admin":
        return True
    membership = db.query(CommunityMembership).filter(
        CommunityMembership.community_id == community_id,
        CommunityMembership.candidate_id == candidate_id,
        CommunityMembership.member_role == "moderator",
    ).first()
    return membership is not None
