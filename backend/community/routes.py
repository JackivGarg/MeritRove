import json
from datetime import timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.dependencies import allow_admin, get_current_user, get_db
from backend.community.response_cache import (
    COMMUNITY_CATALOG_TTL_SECONDS,
    COMMUNITY_DETAIL_TTL_SECONDS,
    community_catalog_cache_key,
    community_detail_cache_key,
    get_cached_response,
    invalidate_cached_responses,
    store_cached_response,
)
from backend.community.models import Community, CommunityBan, CommunityComment, CommunityMembership, CommunityPost, CommunityReaction, ContentReport
from backend.community.schemas import CommunityBanCreate, CommentCreate, CommentUpdate, ContentReportCreate, ModerationUpdate, PostCreate, PostUpdate, ReactionUpdate, ReportStatusUpdate
from backend.community.service import can_moderate, community_author_name, ensure_not_banned, get_active_community, get_community_summary, get_post_payload, list_bookmarked_posts, list_communities, list_joined_feed, list_posts, require_membership
from backend.models import Candidate
from backend.platform.time import utc_now

router = APIRouter(prefix="/community", tags=["Community"])


def invalidate_candidate_community_cache(candidate_id: int, slug: str | None = None) -> None:
    """Keep a student's next Community navigation consistent after a write."""
    keys = [community_catalog_cache_key(candidate_id)]
    if slug:
        keys.append(community_detail_cache_key(candidate_id, slug))
    invalidate_cached_responses(*keys)


def community_slug_for_id(db: Session, community_id: int) -> str | None:
    return db.query(Community.slug).filter(Community.id == community_id).scalar()


@router.get("/moderation/reports")
def moderation_queue(db: Session = Depends(get_db), current_user=Depends(allow_admin)):
    rows = db.query(ContentReport).order_by(ContentReport.status.asc(), ContentReport.created_at.asc()).limit(100).all()
    post_ids = {row.post_id for row in rows if row.post_id is not None}
    comment_ids = {row.comment_id for row in rows if row.comment_id is not None}
    posts = {row.id: row for row in db.query(CommunityPost).filter(CommunityPost.id.in_(post_ids)).all()} if post_ids else {}
    comments = {row.id: row for row in db.query(CommunityComment).filter(CommunityComment.id.in_(comment_ids)).all()} if comment_ids else {}
    return {"reports": [
        {
            "id": row.id,
            "reporter_id": row.reporter_id,
            "post_id": row.post_id,
            "comment_id": row.comment_id,
            "reason": row.reason,
            "category": row.category,
            "status": row.status,
            "resolution_note": row.resolution_note,
            "content_excerpt": (
                posts[row.post_id].body[:240] if row.post_id in posts
                else comments[row.comment_id].body[:240] if row.comment_id in comments
                else "Content is no longer available."
            ),
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]}


@router.patch("/moderation/reports/{report_id}")
def resolve_report(
    report_id: int,
    payload: ReportStatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(allow_admin),
):
    report = db.query(ContentReport).filter(ContentReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Content report not found")
    report.status = payload.status
    report.resolution_note = payload.resolution_note.strip() if payload.resolution_note else None
    report.resolved_at = utc_now()
    db.commit()
    return {"id": report.id, "status": report.status}


@router.get("")
def community_catalog(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, _ = current_user
    cache_key = community_catalog_cache_key(user.id)
    cached = get_cached_response(cache_key)
    if cached is not None:
        return cached
    response = {"communities": list_communities(db, user.id)}
    store_cached_response(cache_key, response, COMMUNITY_CATALOG_TTL_SECONDS)
    return response


@router.get("/bookmarks/posts")
def bookmarked_posts(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Bookmarks are available to students")
    return {"posts": list_bookmarked_posts(db, user.id)}


@router.get("/feed")
def joined_feed(
    limit: int = Query(default=20, ge=1, le=50),
    before_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="My Feed is available to students")
    return list_joined_feed(db, user.id, limit=limit, before_id=before_id)


@router.get("/{slug}")
def community_detail(
    slug: str,
    limit: int = Query(default=20, ge=1, le=50),
    before_id: int | None = Query(default=None, ge=1),
    q: str = Query(default="", max_length=120),
    tag: str = Query(default="", max_length=30),
    sort: Literal["recent", "popular"] = "recent",
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, _ = current_user
    community = get_active_community(db, slug)
    cacheable = before_id is None and not q.strip() and not tag.strip() and sort == "recent" and limit == 20
    cache_key = community_detail_cache_key(user.id, community.slug)
    if cacheable:
        cached = get_cached_response(cache_key)
        if cached is not None:
            return cached
    catalog_item = get_community_summary(db, community, user.id)
    page = list_posts(db, community, user.id, limit=limit, before_id=before_id, query=q, tag=tag, sort=sort)
    response = {"community": catalog_item, **page}
    if cacheable:
        store_cached_response(cache_key, response, COMMUNITY_DETAIL_TTL_SECONDS)
    return response


@router.post("/{slug}/membership", status_code=status.HTTP_201_CREATED)
def join_community(slug: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can join communities")
    community = get_active_community(db, slug)
    ensure_not_banned(db, community.id, user.id)
    existing = db.query(CommunityMembership).filter(
        CommunityMembership.community_id == community.id,
        CommunityMembership.candidate_id == user.id,
    ).first()
    if existing:
        return {"joined": True, "member_role": existing.member_role}
    db.add(CommunityMembership(community_id=community.id, candidate_id=user.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    invalidate_candidate_community_cache(user.id, community.slug)
    return {"joined": True, "member_role": "member"}


@router.delete("/{slug}/membership")
def leave_community(slug: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can leave communities")
    community = get_active_community(db, slug)
    membership = db.query(CommunityMembership).filter(
        CommunityMembership.community_id == community.id,
        CommunityMembership.candidate_id == user.id,
    ).first()
    if membership and membership.member_role == "moderator":
        raise HTTPException(status_code=409, detail="A moderator role must be reassigned before leaving")
    if membership:
        db.delete(membership)
        db.commit()
    invalidate_candidate_community_cache(user.id, community.slug)
    return {"joined": False}


@router.post("/{slug}/posts", status_code=status.HTTP_201_CREATED)
def create_post(slug: str, payload: PostCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can create community posts")
    community = get_active_community(db, slug)
    require_membership(db, community.id, user.id)
    duplicate = db.query(CommunityPost).filter(
        CommunityPost.community_id == community.id,
        CommunityPost.author_id == user.id,
        CommunityPost.title == payload.title,
        CommunityPost.body == payload.body,
        CommunityPost.created_at >= utc_now() - timedelta(seconds=60),
    ).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="This post was already submitted")
    post = CommunityPost(
        community_id=community.id,
        author_id=user.id,
        title=payload.title.strip(),
        body=payload.body.strip(),
        tags_json=json.dumps(payload.tags, ensure_ascii=False),
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    invalidate_candidate_community_cache(user.id, community.slug)
    return get_post_payload(db, post, user.id)


@router.get("/posts/{post_id}")
def post_detail(post_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, _ = current_user
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id, CommunityPost.status == "active").first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return {"post": get_post_payload(db, post, user.id)}


@router.patch("/posts/{post_id}")
def update_post(post_id: int, payload: PostUpdate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can edit posts")
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id, CommunityPost.status == "active").first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own posts")
    ensure_not_banned(db, post.community_id, user.id)
    post.title = payload.title
    post.body = payload.body
    post.tags_json = json.dumps(payload.tags, ensure_ascii=False)
    post.updated_at = utc_now()
    db.commit()
    db.refresh(post)
    invalidate_candidate_community_cache(user.id, community_slug_for_id(db, post.community_id))
    return get_post_payload(db, post, user.id)


@router.delete("/posts/{post_id}")
def delete_post(post_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can delete posts")
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id, CommunityPost.status == "active").first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own posts")
    post.status = "deleted"
    post.updated_at = utc_now()
    db.commit()
    invalidate_candidate_community_cache(user.id, community_slug_for_id(db, post.community_id))
    return {"deleted": True, "post_id": post_id}


@router.get("/posts/{post_id}/comments")
def post_comments(post_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, _ = current_user
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id, CommunityPost.status == "active").first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    rows = db.query(CommunityComment).filter(
        CommunityComment.post_id == post_id,
        CommunityComment.status == "active",
    ).order_by(CommunityComment.created_at.asc()).limit(100).all()
    author_ids = {row.author_id for row in rows}
    authors = {
        row.id: community_author_name(row)
        for row in db.query(Candidate).filter(Candidate.id.in_(author_ids)).all()
    } if author_ids else {}
    return {"comments": [
        {
            "id": row.id,
            "post_id": row.post_id,
            "author_id": row.author_id,
            "author_name": authors.get(row.author_id, "Community member"),
            "body": row.body,
            "created_at": row.created_at.isoformat(),
            "updated_at": row.updated_at.isoformat(),
            "is_owner": row.author_id == user.id,
        }
        for row in rows
    ]}


@router.post("/posts/{post_id}/comments", status_code=status.HTTP_201_CREATED)
def create_comment(post_id: int, payload: CommentCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can comment")
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id, CommunityPost.status == "active").first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    require_membership(db, post.community_id, user.id)
    duplicate = db.query(CommunityComment).filter(
        CommunityComment.post_id == post.id,
        CommunityComment.author_id == user.id,
        CommunityComment.body == payload.body,
        CommunityComment.created_at >= utc_now() - timedelta(seconds=60),
    ).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="This comment was already submitted")
    comment = CommunityComment(post_id=post.id, author_id=user.id, body=payload.body.strip())
    db.add(comment)
    db.commit()
    db.refresh(comment)
    invalidate_candidate_community_cache(user.id, community_slug_for_id(db, post.community_id))
    return {
        "id": comment.id,
        "post_id": post.id,
        "author_id": user.id,
        "author_name": community_author_name(user),
        "body": comment.body,
        "created_at": comment.created_at.isoformat(),
        "updated_at": comment.updated_at.isoformat(),
        "is_owner": True,
    }


@router.patch("/comments/{comment_id}")
def update_comment(comment_id: int, payload: CommentUpdate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can edit comments")
    comment = db.query(CommunityComment).filter(CommunityComment.id == comment_id, CommunityComment.status == "active").first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.author_id != user.id:
        raise HTTPException(status_code=403, detail="You can only edit your own comments")
    post = db.query(CommunityPost).filter(CommunityPost.id == comment.post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    ensure_not_banned(db, post.community_id, user.id)
    comment.body = payload.body
    comment.updated_at = utc_now()
    db.commit()
    invalidate_candidate_community_cache(user.id, community_slug_for_id(db, post.community_id))
    return {"id": comment.id, "post_id": comment.post_id, "body": comment.body, "updated_at": comment.updated_at.isoformat(), "is_owner": True}


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can delete comments")
    comment = db.query(CommunityComment).filter(CommunityComment.id == comment_id, CommunityComment.status == "active").first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    if comment.author_id != user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own comments")
    post = db.query(CommunityPost).filter(CommunityPost.id == comment.post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    comment.status = "deleted"
    comment.updated_at = utc_now()
    db.commit()
    invalidate_candidate_community_cache(user.id, community_slug_for_id(db, post.community_id))
    return {"deleted": True, "comment_id": comment_id}


@router.put("/posts/{post_id}/reaction")
def update_reaction(post_id: int, payload: ReactionUpdate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can react to posts")
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id, CommunityPost.status == "active").first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    require_membership(db, post.community_id, user.id)
    existing = db.query(CommunityReaction).filter(
        CommunityReaction.post_id == post_id,
        CommunityReaction.candidate_id == user.id,
        CommunityReaction.reaction_type == payload.reaction_type,
    ).first()
    if payload.active and not existing:
        db.add(CommunityReaction(post_id=post_id, candidate_id=user.id, reaction_type=payload.reaction_type))
    elif not payload.active and existing:
        db.delete(existing)
    db.commit()
    invalidate_candidate_community_cache(user.id, community_slug_for_id(db, post.community_id))
    return {"reaction_type": payload.reaction_type, "active": payload.active}


@router.post("/reports", status_code=status.HTTP_201_CREATED)
def report_content(payload: ContentReportCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only students can report content")
    if payload.post_id is not None:
        target = db.query(CommunityPost).filter(CommunityPost.id == payload.post_id).first()
    else:
        target = db.query(CommunityComment).filter(CommunityComment.id == payload.comment_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Content not found")
    report = ContentReport(
        reporter_id=user.id,
        post_id=payload.post_id,
        comment_id=payload.comment_id,
        reason=payload.reason.strip(),
        category=payload.category,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": report.id, "status": report.status}


@router.post("/{slug}/moderation/bans/{candidate_id}")
def suspend_member(
    slug: str,
    candidate_id: int,
    payload: CommunityBanCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    community = get_active_community(db, slug)
    if not can_moderate(db, community.id, user.id, role):
        raise HTTPException(status_code=403, detail="Moderator access required")
    target = db.query(Candidate).filter(Candidate.id == candidate_id, Candidate.role == "candidate").first()
    if not target:
        raise HTTPException(status_code=404, detail="Community member not found")
    expires_at = payload.expires_at
    if expires_at and expires_at.tzinfo is not None:
        expires_at = expires_at.astimezone(timezone.utc).replace(tzinfo=None)
    existing = db.query(CommunityBan).filter(
        CommunityBan.community_id == community.id,
        CommunityBan.candidate_id == candidate_id,
    ).first()
    if existing:
        existing.reason = payload.reason
        existing.expires_at = expires_at
        existing.created_by = user.id
        existing.created_at = utc_now()
    else:
        db.add(CommunityBan(
            community_id=community.id,
            candidate_id=candidate_id,
            created_by=user.id,
            reason=payload.reason,
            expires_at=expires_at,
        ))
    membership = db.query(CommunityMembership).filter(
        CommunityMembership.community_id == community.id,
        CommunityMembership.candidate_id == candidate_id,
    ).first()
    if membership:
        db.delete(membership)
    db.commit()
    return {"suspended": True, "candidate_id": candidate_id, "expires_at": expires_at.isoformat() if expires_at else None}


@router.delete("/{slug}/moderation/bans/{candidate_id}")
def restore_member(
    slug: str,
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    community = get_active_community(db, slug)
    if not can_moderate(db, community.id, user.id, role):
        raise HTTPException(status_code=403, detail="Moderator access required")
    row = db.query(CommunityBan).filter(
        CommunityBan.community_id == community.id,
        CommunityBan.candidate_id == candidate_id,
    ).first()
    if row:
        db.delete(row)
        db.commit()
    return {"suspended": False, "candidate_id": candidate_id}


@router.patch("/moderation/{content_type}/{content_id}")
def moderate_content(
    content_type: str,
    content_id: int,
    payload: ModerationUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if content_type == "post":
        content = db.query(CommunityPost).filter(CommunityPost.id == content_id).first()
        community_id = content.community_id if content else None
    elif content_type == "comment":
        content = db.query(CommunityComment).filter(CommunityComment.id == content_id).first()
        post = db.query(CommunityPost).filter(CommunityPost.id == content.post_id).first() if content else None
        community_id = post.community_id if post else None
    else:
        raise HTTPException(status_code=400, detail="Unsupported content type")
    if not content or community_id is None:
        raise HTTPException(status_code=404, detail="Content not found")
    if not can_moderate(db, community_id, user.id, role):
        raise HTTPException(status_code=403, detail="Moderator access required")
    content.status = payload.status
    db.commit()
    return {"id": content_id, "content_type": content_type, "status": payload.status}
