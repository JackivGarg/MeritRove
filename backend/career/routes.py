import asyncio
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.api.dependencies import get_current_user, get_db
from backend.models import DsaAttempt, InterviewSession, ResumeReview
from backend.readiness.models import PlacementReadinessSnapshot
from backend.readiness.routes import invalidate_readiness_cache
from backend.services.cache_service import cache_service
from backend.services.interview_persistence_service import create_resume_review
from backend.services.resume_parser import candidate_profile_from_structure, extract_text_from_pdf, structure_resume_text
from backend.services.resume_review_service import review_resume

router = APIRouter(prefix="/career", tags=["Career"])
logger = logging.getLogger("interviewer.career")


def _sortable_utc(value: datetime | None) -> datetime:
    """Compare timestamps safely when old database rows mix timezone styles."""
    if value is None:
        return datetime.min.replace(tzinfo=timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _activity_cache_key(candidate_id: int, limit: int) -> str:
    return cache_service.key("candidate", candidate_id, "career-activity", limit)


def _invalidate_activity_cache(candidate_id: int) -> None:
    # The client and home workspace use the endpoint's default limit.
    cache_service.delete(_activity_cache_key(candidate_id, 12))


def _loads(value: str | None, fallback):
    try:
        return json.loads(value) if value else fallback
    except (TypeError, ValueError):
        return fallback


def _resume_review_payload(row: ResumeReview, *, include_details: bool = False) -> dict:
    payload = {
        "id": row.id,
        "session_id": row.session_id,
        "target_role": row.target_role,
        "ats_score": row.ats_score,
        "created_at": row.created_at.isoformat(),
        "standalone": row.session_id is None,
    }
    if include_details:
        payload.update({
            "extracted": _loads(row.extracted_json, {}),
            "suggestions": _loads(row.suggestions_json, []),
            "review": _loads(row.raw_review_json, {}),
        })
    return payload


@router.post("/resume-review")
async def standalone_resume_review(
    file: UploadFile = File(...),
    target_role: str = Form(default="", max_length=180),
    job_description: str = Form(default="", max_length=12000),
    analysis_mode: str = Form(default="review", max_length=20),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Resume analysis is available to students")
    if file.content_type not in {"application/pdf", "application/octet-stream"} and not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Upload a PDF resume")
    resume_bytes = await file.read()
    if not resume_bytes or len(resume_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Resume PDF must be between 1 byte and 8 MB")
    if not resume_bytes.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF")
    mode = analysis_mode.strip().lower()
    if mode not in {"review", "alignment"}:
        raise HTTPException(status_code=400, detail="Resume analysis mode must be review or alignment")
    if mode == "alignment" and not job_description.strip():
        raise HTTPException(status_code=400, detail="Paste a job description to run resume alignment")
    try:
        resume_text = await asyncio.to_thread(extract_text_from_pdf, resume_bytes)
        # Standalone review already has deterministic sections and sends each
        # one to the 20B evaluator. A second whole-resume profile call duplicated
        # work, consumed rate limits, and could contradict confirmed sections.
        structured = await asyncio.to_thread(structure_resume_text, resume_text)
        profile = candidate_profile_from_structure(structured)
        review = await asyncio.to_thread(
            review_resume,
            resume_text,
            {
                "title": target_role.strip() or "General resume review",
                "description": job_description.strip() if mode == "alignment" else "",
                "skills_required": "",
                "has_job_description": mode == "alignment" and bool(job_description.strip()),
            },
            profile,
            analysis_mode=mode,
        )
    except Exception as exc:
        logger.exception("[ResumeAnalysis] Standalone resume review failed for candidate %s", user.id)
        raise HTTPException(status_code=422, detail="Could not analyse this resume. Check the PDF text and try again.") from exc
    review_id = await asyncio.to_thread(
        create_resume_review,
        candidate_id=user.id,
        session_id=None,
        target_role=target_role.strip() or "General resume review",
        ats_score=float(review.get("ats_score", 0)),
        extracted=review.get("extracted", profile),
        suggestions=review.get("suggestions", []),
        raw_review=review,
    )
    invalidate_readiness_cache(user.id)
    _invalidate_activity_cache(user.id)
    return {"resume_review_id": review_id, "review": review}


@router.get("/resume-reviews")
def resume_review_history(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Resume analysis is available to students")
    rows = db.query(ResumeReview).filter(ResumeReview.candidate_id == user.id).order_by(
        ResumeReview.created_at.desc(), ResumeReview.id.desc()
    ).limit(20).all()
    return {"reviews": [_resume_review_payload(row) for row in rows]}


@router.get("/resume-reviews/{review_id}")
def resume_review_detail(
    review_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Resume analysis is available to students")
    row = db.query(ResumeReview).filter(
        ResumeReview.id == review_id,
        ResumeReview.candidate_id == user.id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Resume review not found")
    return _resume_review_payload(row, include_details=True)


@router.delete("/resume-reviews/{review_id}")
def delete_resume_review(
    review_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Resume analysis is available to students")
    row = db.query(ResumeReview).filter(
        ResumeReview.id == review_id,
        ResumeReview.candidate_id == user.id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Resume review not found")
    db.delete(row)
    db.commit()
    invalidate_readiness_cache(user.id)
    _invalidate_activity_cache(user.id)
    return {"deleted": True, "resume_review_id": review_id}


@router.get("/activity")
def career_activity(
    limit: int = 12,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Career activity is available to students")
    bounded_limit = max(3, min(limit, 30))
    cache_key = _activity_cache_key(user.id, bounded_limit)
    cached = cache_service.get_json(cache_key)
    if isinstance(cached, dict):
        return cached
    sessions = db.query(InterviewSession).filter(
        InterviewSession.candidate_id == user.id,
    ).order_by(InterviewSession.updated_at.desc(), InterviewSession.id.desc()).limit(bounded_limit).all()
    reviews = db.query(ResumeReview).filter(
        ResumeReview.candidate_id == user.id,
    ).order_by(ResumeReview.created_at.desc(), ResumeReview.id.desc()).limit(bounded_limit).all()
    attempts = db.query(DsaAttempt).join(
        InterviewSession, DsaAttempt.session_id == InterviewSession.id,
    ).filter(
        InterviewSession.candidate_id == user.id,
    ).order_by(DsaAttempt.updated_at.desc(), DsaAttempt.id.desc()).limit(bounded_limit).all()
    snapshots = db.query(PlacementReadinessSnapshot).filter(
        PlacementReadinessSnapshot.candidate_id == user.id,
    ).order_by(PlacementReadinessSnapshot.generated_at.desc(), PlacementReadinessSnapshot.id.desc()).limit(3).all()

    activity: list[dict] = []
    for row in sessions:
        activity.append({
            "id": f"interview-{row.id}",
            "type": "interview",
            "title": row.session_title or row.target_role or "Interview practice",
            "summary": f"{row.interview_type.title()} interview · {row.status.replace('_', ' ').title()}",
            "status": row.status,
            "route": "reports" if row.status == "completed" else "career",
            "occurred_at": row.updated_at,
            "source_id": row.id,
        })
    for row in reviews:
        activity.append({
            "id": f"resume-{row.id}",
            "type": "resume",
            "title": row.target_role or "Resume analysis",
            "summary": f"ATS readiness score {row.ats_score:.0f}/100",
            "status": "completed",
            "route": "resume",
            "occurred_at": row.created_at,
            "source_id": row.id,
        })
    for row in attempts:
        activity.append({
            "id": f"dsa-{row.id}",
            "type": "dsa",
            "title": row.question_title or "DSA practice",
            "summary": f"{row.language.title()} · {row.status.replace('_', ' ').title()}",
            "status": row.status,
            "route": "predefined",
            "occurred_at": row.updated_at,
            "source_id": row.id,
        })
    for row in snapshots:
        score = f"{row.overall_score:.0f}/100" if row.overall_score is not None else "building evidence"
        activity.append({
            "id": f"readiness-{row.id}",
            "type": "readiness",
            "title": "Placement readiness updated",
            "summary": f"Readiness {score} · {row.confidence.replace('_', ' ')} confidence",
            "status": row.confidence,
            "route": "readiness",
            "occurred_at": row.generated_at,
            "source_id": row.id,
        })
    activity.sort(key=lambda item: _sortable_utc(item["occurred_at"]), reverse=True)
    for item in activity:
        item["occurred_at"] = item["occurred_at"].isoformat()

    latest_incomplete = next((row for row in sessions if row.status != "completed"), None)
    payload = {
        "activity": activity[:bounded_limit],
        "latest_incomplete_interview": {
            "session_id": latest_incomplete.id,
            "title": latest_incomplete.session_title or latest_incomplete.target_role or "Interview practice",
            "status": latest_incomplete.status,
        } if latest_incomplete else None,
    }
    # Activity is a derived home summary. Keep it warm for background tab
    # refreshes while explicit resume mutations invalidate it immediately.
    cache_service.set_json(cache_key, payload, 3 * 60)
    return payload
