import asyncio
import json as json_module
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import case, func
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware

from backend.logging_config import setup_logging

setup_logging()

from backend.api.dependencies import allow_admin, allow_candidate, get_current_user, get_db
from backend.api.paths import API_V1_PREFIX
from backend.api.router import api_router
from backend.auth import create_access_token, decode_token, get_password_hash, verify_password
from backend.core.config import settings
from backend.database import SessionLocal
from backend.models import (
    Candidate,
    CandidateMemory,
    CustomInterview,
    InterviewEvent,
    InterviewSession,
    InterviewTemplate,
    ResumeReview,
    UserBehaviorRaw,
)
from backend.schemas import CandidateCreate, CandidateResponse, InterviewChatRequest, InterviewConfidenceFeedback, LoginRequest, TokenResponse
from backend.services.behavior_insight_service import get_behavior_summary_for_candidate, summarize_pending_behavior
from backend.services.cache_service import cache_service
from backend.services.company_mode_service import build_company_question_file, get_company_mode_config, list_company_modes
from backend.services.interview_mode_config import apply_mode_to_question_file, ensure_hybrid_dsa_topic, get_mode_config, normalize_interview_type
from backend.services.interview_persistence_service import (
    create_custom_interview,
    create_interview_session,
    get_candidate_interview_context,
    create_resume_review,
    get_candidate_memory,
    get_session_insights,
    get_session_context,
    log_event,
    update_resume_review,
    update_interview_question_file,
)
from backend.services.performance_telemetry import begin_request, end_request
from backend.services.dsa_session_service import dsa_session_service
from backend.services.local_dsa_helper_service import local_dsa_helper_service
from backend.services.post_interview_chat_service import answer_interview_chat, cleanup_expired_chat_contexts, invalidate_post_interview_chat_context
from backend.services.post_interview_report_service import ensure_post_interview_report
from backend.services.question_file_generator import generate_question_file
from backend.services.resume_parser import extract_candidate_profile, extract_text_from_pdf
from backend.services.resume_review_service import review_resume
from backend.services.bootstrap_service import initialize_database, seed_current_product_data
from backend.services.llm_client import flush_langfuse
from backend.services.voice_handler import handle_voice_session
from backend.services.interview_context_v2 import build_interview_brief, refine_interview_brief, enabled
from backend.services.interview_time_budget import CLOSING_TEXT
from backend.services.interview_persistence_service import claim_runtime_connection, is_runtime_owner
from backend.graph.adaptive_interviewer import prepare_opening
from backend.graph.graph import warm_interview_runtime
from backend.services.interview_transport import prepare_opening_audio
from backend.services.company_interview_context import topic_requires_dsa

logger = logging.getLogger("interviewer.api")


@asynccontextmanager
async def application_lifespan(_: FastAPI):
    await asyncio.to_thread(warm_interview_runtime)
    initialize_database()
    seed_current_product_data()
    maintenance_task: Optional[asyncio.Task] = None
    if settings.maintenance_loop_enabled:
        async def maintenance_loop() -> None:
            while True:
                await asyncio.sleep(settings.maintenance_interval_seconds)
                try:
                    deleted = await asyncio.to_thread(cleanup_expired_chat_contexts)
                    summarized = await asyncio.to_thread(summarize_pending_behavior)
                    logger.info("[Maintenance] chat_deleted=%s behavior=%s", deleted, summarized)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning("[Maintenance] cycle failed: %s", exc)

        maintenance_task = asyncio.create_task(maintenance_loop())
    try:
        yield
    finally:
        if maintenance_task:
            maintenance_task.cancel()
            try:
                await maintenance_task
            except asyncio.CancelledError:
                pass
        flush_langfuse()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=application_lifespan,
)
_prepared_interviews: Dict[int, dict] = {}


def _loads_json(text: Optional[str], fallback: Any) -> Any:
    if not text:
        return fallback
    try:
        return json_module.loads(text)
    except Exception:
        return fallback


def _prepared_cache_key(candidate_id: int, session_id: int) -> str:
    return cache_service.key("candidate", candidate_id, "session", session_id, "prepared")


def _candidate_profile_cache_key(candidate_id: int) -> str:
    return cache_service.key("candidate", candidate_id, "profile")


def _invalidate_candidate_home_cache(candidate_id: int) -> None:
    """Invalidate derived home summaries after new interview evidence exists."""
    cache_service.delete(cache_service.key("candidate", candidate_id, "readiness"))
    cache_service.delete(cache_service.key("candidate", candidate_id, "career-activity", 12))


def _cache_candidate_profile(user: Candidate) -> None:
    cache_service.set_json(
        _candidate_profile_cache_key(user.id),
        {
            "user_id": user.id,
            "candidate_id": user.id,
            "username": user.name or user.email,
            "email": user.email,
            "role": user.role,
            "skills": user.skills or "",
            "experience": user.experience or "",
        },
        30 * 60,
    )


def _cache_prepared_interview(candidate_id: int, session_id: int, prepared: Dict[str, Any]) -> None:
    # Prepared data is derived context only; the original PDF is never cached.
    cache_service.set_json(_prepared_cache_key(candidate_id, session_id), prepared, 40 * 60)


def _candidate_question_file(question_file: Dict[str, Any]) -> Dict[str, Any]:
    """Return only preparation metadata that is safe for the candidate UI."""
    public_topics = []
    for topic in question_file.get("topics") or []:
        if not isinstance(topic, dict):
            continue
        public_topics.append(
            {
                "topic": topic.get("topic") or topic.get("round_name"),
                "round_name": topic.get("round_name") or topic.get("topic"),
                "round_key": topic.get("round_key"),
                "round_order": topic.get("round_order"),
                "round_type": topic.get("round_type"),
                "difficulty": topic.get("difficulty") or topic.get("level"),
                "level": topic.get("level") or topic.get("difficulty"),
            }
        )
    return {
        "mode": question_file.get("mode"),
        "interview_type": question_file.get("interview_type"),
        "company": question_file.get("company"),
        "company_display_name": question_file.get("company_display_name"),
        "role_key": question_file.get("role_key"),
        "role_label": question_file.get("role_label"),
        "flow_type": question_file.get("flow_type"),
        "topics": public_topics,
    }


def _normalize_insights_payload(insights: Optional[dict]) -> Optional[dict]:
    if not insights:
        return insights
    session = insights.get("session")
    if not isinstance(session, dict):
        session = {}
        insights["session"] = session
    final_report = session.get("final_report")
    if not isinstance(final_report, dict):
        session["final_report"] = {
            "verdict": "Report in progress",
            "summary": str(final_report or "The report could not be normalized yet."),
            "technical_score": None,
            "behavioral_score": None,
            "confidence_score": None,
            "strengths": [],
            "weaknesses": [],
            "roundwise_analysis": [],
            "per_topic_breakdown": [],
        }
    session["report_status"] = _canonical_report_status(session.get("final_report"))
    if not isinstance(insights.get("dsa_attempts"), list):
        insights["dsa_attempts"] = []
    return insights


def _canonical_report_status(report: Any) -> str:
    if not isinstance(report, dict) or not report:
        return "not_generated"
    explicit = str(report.get("report_status") or "").strip()
    if explicit in {"ready", "insufficient_evidence", "generation_failed"}:
        return explicit
    verdict = str(report.get("verdict") or "").strip()
    if verdict in {"Insufficient Signal", "Evidence Limited"}:
        return "insufficient_evidence"
    if verdict in {"Error", "Needs Review", "Report in progress"}:
        return "generation_failed"
    has_score = any(
        isinstance(report.get(key), (int, float))
        for key in ("technical_score", "behavioral_score", "confidence_score")
    )
    if verdict in {"Strong Performance", "Interview Ready", "Needs Practice", "Significant Gaps"} and has_score:
        return "ready"
    return "generation_failed"


def _rebuild_prepared_interview_from_session(db: Session, session: InterviewSession) -> Optional[dict]:
    """Recover websocket prep context after backend restart or browser refresh."""
    resume_profile = _loads_json(session.resume_profile_json, {})
    question_file = _loads_json(session.question_file_json, {})
    if not question_file:
        return None

    resume_review = (
        db.query(ResumeReview)
        .filter(ResumeReview.session_id == session.id, ResumeReview.candidate_id == session.candidate_id)
        .order_by(ResumeReview.id.desc())
        .first()
    )
    custom_details = ""
    if session.custom_interview_id:
        custom = db.query(CustomInterview).filter(CustomInterview.id == session.custom_interview_id).first()
        details = _loads_json(custom.details_json if custom else None, {})
        custom_details = details.get("details", "") if isinstance(details, dict) else ""

    return {
        "job_id": session.id,
        "candidate_id": session.candidate_id,
        "interview_type": session.interview_type,
        "mode_config": question_file.get("mode_config") or get_mode_config(session.interview_type),
        "company_name": session.company,
        "role_key": session.role_key,
        "target_role": session.target_role,
        "custom_details": custom_details,
        "resume_profile": resume_profile,
        "resume_review": _loads_json(resume_review.raw_review_json, {}) if resume_review else {},
        "resume_review_id": resume_review.id if resume_review else None,
        "question_file": question_file,
        "interview_session_id": session.id,
    }


def _load_websocket_startup(email: str, session_id: int) -> Optional[Dict[str, Any]]:
    """Read only the WebSocket startup data, then release the database connection.

    Voice sessions can run for many minutes. Keeping a request-scoped SQLAlchemy
    session alive for that duration exhausts the connection pool under even a
    handful of concurrent interviews.
    """
    db = SessionLocal()
    try:
        candidate = db.query(Candidate).filter(Candidate.email == email).first()
        session = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == session_id, InterviewSession.candidate_id == candidate.id)
            .first()
            if candidate
            else None
        )
        if not candidate or not session:
            return None

        prepared = _prepared_interviews.get(session_id)
        if not prepared:
            cached_prepared = cache_service.get_json(_prepared_cache_key(candidate.id, session_id))
            if isinstance(cached_prepared, dict):
                prepared = cached_prepared
                _prepared_interviews[session_id] = prepared
                logger.info("[WS] Restored prepared interview context from Redis for session %s", session_id)
        if not prepared:
            prepared = _rebuild_prepared_interview_from_session(db, session)
            if not prepared:
                return None
            _prepared_interviews[session_id] = prepared
            _cache_prepared_interview(candidate.id, session_id, prepared)
            logger.info("[WS] Rebuilt prepared interview context from persisted session %s", session_id)

        return {
            "candidate": {
                "id": candidate.id,
                "name": candidate.name,
                "email": candidate.email,
                "role": candidate.role,
                "skills": candidate.skills,
                "experience": candidate.experience,
            },
            "session": {
                "id": session.id,
                "target_role": session.target_role,
                "session_title": session.session_title,
            },
            "prepared": prepared,
        }
    finally:
        db.close()


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        t0 = time.time()
        telemetry_token = begin_request(f"{request.method} {request.url.path}") if settings.performance_telemetry_enabled else None
        response_status = 500
        logger.info("-> %s %s", request.method, request.url.path)
        try:
            response = await call_next(request)
            response_status = response.status_code
            logger.info("<- %s %s | %s | %sms", request.method, request.url.path, response.status_code, round((time.time() - t0) * 1000, 1))
            return response
        except Exception as exc:
            logger.error("x %s %s | %s", request.method, request.url.path, exc)
            raise
        finally:
            if telemetry_token is not None:
                end_request(telemetry_token, status_code=response_status)


app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


def _has_internal_or_admin_access(db: Session, x_internal_secret: Optional[str], authorization: Optional[str]) -> bool:
    expected_secret = os.getenv("INTERNAL_CRON_SECRET", "").strip()
    if expected_secret and x_internal_secret == expected_secret:
        return True
    if authorization and authorization.lower().startswith("bearer "):
        try:
            payload = decode_token(authorization.split(" ", 1)[1])
            return bool(payload.get("role") == "admin" and db.query(Candidate).filter(Candidate.email == payload.get("sub")).first())
        except Exception:
            return False
    return False


@app.get("/", include_in_schema=False)
@app.get(f"{API_V1_PREFIX}/me", tags=["Account"])
def api_landing(current_user=Depends(get_current_user)):
    user, role = current_user
    cache_key = _candidate_profile_cache_key(user.id)
    cached = cache_service.get_json(cache_key)
    if isinstance(cached, dict) and cached.get("role") == role:
        cached.setdefault("user_id", cached.get("candidate_id", user.id))
        return {"status": "authenticated", **cached}
    payload = {
        "status": "authenticated",
        "role": role,
        "user_id": user.id,
        "candidate_id": user.id,
        "username": user.name or user.email,
        "email": user.email,
    }
    _cache_candidate_profile(user)
    return payload


@app.post("/login", response_model=TokenResponse, include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/auth/login", response_model=TokenResponse, tags=["Authentication"])
def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(Candidate).filter(Candidate.email == request.email).first()
    if user and verify_password(request.password, user.password):
        user.last_login_at = datetime.utcnow()
        db.commit()
        _cache_candidate_profile(user)
        token = create_access_token({"sub": user.email, "role": user.role, "candidate_id": user.id})
        return TokenResponse(access_token=token, token_type="bearer", role=user.role)
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.post("/signup/candidate", response_model=CandidateResponse, include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/auth/signup/candidate", response_model=CandidateResponse, tags=["Authentication"])
def signup_candidate(candidate: CandidateCreate, db: Session = Depends(get_db)):
    existing = db.query(Candidate).filter(Candidate.email == candidate.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    new_candidate = Candidate(
        name=candidate.name,
        email=candidate.email,
        password=get_password_hash(candidate.password),
        role="candidate",
        phone=candidate.phone,
        skills=candidate.skills,
        experience=candidate.experience,
    )
    db.add(new_candidate)
    db.commit()
    db.refresh(new_candidate)
    _cache_candidate_profile(new_candidate)
    return new_candidate


@app.get("/api/interview/templates", include_in_schema=False)
@app.get(f"{API_V1_PREFIX}/interview/templates", tags=["Interview"])
def list_interview_templates(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    cache_key = cache_service.key("templates")
    cached = cache_service.get_json(cache_key)
    if isinstance(cached, list):
        return cached
    rows = db.query(InterviewTemplate).filter(InterviewTemplate.is_active == "yes").order_by(InterviewTemplate.id.asc()).all()
    result = []
    for row in rows:
        try:
            config = json_module.loads(row.config_json or "{}")
        except Exception:
            config = {}
        result.append(
            {
            "id": row.id,
            "template_key": row.template_key,
            "title": row.title,
            "interview_type": row.interview_type,
            "company": row.company,
            "role_label": row.role_label,
            "description": row.description,
                "topics": config.get("topics", []),
                "config": config,
                "editable": False,
        }
        )
    cache_service.set_json(cache_key, result, 24 * 60 * 60)
    return result


@app.get("/api/company-mode/{company}", tags=["Company Mode"], include_in_schema=False)
@app.get(f"{API_V1_PREFIX}/company-mode/{{company}}", tags=["Company Mode"])
def get_company_mode_preview(company: str, role_key: Optional[str] = None, current_user=Depends(get_current_user)):
    normalized_company = (company or "").strip().lower().replace(" ", "_")
    normalized_role = (role_key or "none").strip().lower().replace(" ", "_")
    cache_key = cache_service.key("company", "preview", normalized_company, normalized_role)
    cached = cache_service.get_json(cache_key)
    if isinstance(cached, dict):
        return cached
    try:
        preview = build_company_question_file(company, role_key=role_key, include_leetcode_preview=True)
        cache_service.set_json(cache_key, preview, 6 * 60 * 60)
        return preview
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        config = get_company_mode_config(company)
        fallback = build_company_question_file(company, role_key=role_key, include_leetcode_preview=False)
        fallback["leetcode_error"] = "LeetCode preview unavailable. Check Supabase connection/import."
        fallback["company_display_name"] = config["display_name"]
        return fallback


@app.get("/api/company-mode", tags=["Company Mode"], include_in_schema=False)
@app.get(f"{API_V1_PREFIX}/company-mode", tags=["Company Mode"])
def get_company_mode_catalog(current_user=Depends(get_current_user)):
    cache_key = cache_service.key("company", "catalog")
    cached = cache_service.get_json(cache_key)
    if isinstance(cached, dict):
        return cached
    catalog = list_company_modes()
    cache_service.set_json(cache_key, catalog, 24 * 60 * 60)
    return catalog


@app.get("/candidate/sessions", include_in_schema=False)
@app.get(f"{API_V1_PREFIX}/candidate/sessions", tags=["Interview"])
def get_candidate_sessions(db: Session = Depends(get_db), current_user=Depends(allow_candidate)):
    user, _ = current_user
    rows = db.query(InterviewSession).filter(InterviewSession.candidate_id == user.id).order_by(InterviewSession.created_at.desc()).all()
    result = []
    for row in rows:
        report_status = _canonical_report_status(_loads_json(row.final_report_json, {}))
        result.append({
            "id": row.id,
            "title": row.session_title,
            "interview_type": row.interview_type,
            "company": row.company,
            "target_role": row.target_role,
            "status": row.status,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "started_at": row.started_at.isoformat() if row.started_at else None,
            "ended_at": row.ended_at.isoformat() if row.ended_at else None,
            "has_report": report_status == "ready",
            "report_status": report_status,
        })
    return result


@app.get("/admin/users", tags=["Admin"], include_in_schema=False)
@app.get(f"{API_V1_PREFIX}/admin/users", tags=["Admin"])
def get_admin_users_overview(db: Session = Depends(get_db), current_user=Depends(allow_admin)):
    candidates = db.query(Candidate).order_by(Candidate.created_at.asc()).all()
    candidate_ids = [candidate.id for candidate in candidates]
    memories = {
        row.candidate_id: row
        for row in db.query(CandidateMemory).filter(CandidateMemory.candidate_id.in_(candidate_ids)).all()
    } if candidate_ids else {}
    all_sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.candidate_id.in_(candidate_ids))
        .order_by(InterviewSession.candidate_id.asc(), InterviewSession.created_at.desc())
        .all()
    ) if candidate_ids else []
    sessions_by_candidate: Dict[int, List[InterviewSession]] = {candidate_id: [] for candidate_id in candidate_ids}
    session_counts: Dict[int, int] = {candidate_id: 0 for candidate_id in candidate_ids}
    for interview in all_sessions:
        session_counts[interview.candidate_id] += 1
        if len(sessions_by_candidate[interview.candidate_id]) < 25:
            sessions_by_candidate[interview.candidate_id].append(interview)
    behavior_stats = {
        int(candidate_id): (int(pending or 0), int(flushed or 0))
        for candidate_id, pending, flushed in (
            db.query(
                UserBehaviorRaw.candidate_id,
                func.sum(case((UserBehaviorRaw.flushed_at.is_(None), 1), else_=0)),
                func.sum(case((UserBehaviorRaw.flushed_at.is_not(None), 1), else_=0)),
            )
            .filter(UserBehaviorRaw.candidate_id.in_(candidate_ids))
            .group_by(UserBehaviorRaw.candidate_id)
            .all()
            if candidate_ids
            else []
        )
    }
    recent_session_ids = [row.id for rows in sessions_by_candidate.values() for row in rows]
    event_counts = {
        int(session_id): int(count or 0)
        for session_id, count in (
            db.query(InterviewEvent.session_id, func.count(InterviewEvent.id))
            .filter(InterviewEvent.session_id.in_(recent_session_ids))
            .group_by(InterviewEvent.session_id)
            .all()
            if recent_session_ids
            else []
        )
    }
    result = []
    for candidate in candidates:
        sessions = sessions_by_candidate.get(candidate.id, [])
        memory = memories.get(candidate.id)
        pending_raw, flushed_raw = behavior_stats.get(candidate.id, (0, 0))
        session_payload = [
            {
                "id": row.id,
                "title": row.session_title,
                "interview_type": row.interview_type,
                "company": row.company,
                "status": row.status,
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "started_at": row.started_at.isoformat() if row.started_at else None,
                "ended_at": row.ended_at.isoformat() if row.ended_at else None,
            }
            for row in sessions
        ]
        session_ids = [row.id for row in sessions]
        event_count = sum(event_counts.get(session_id, 0) for session_id in session_ids)
        result.append(
            {
                "id": candidate.id,
                "username": candidate.email,
                "role": candidate.role,
                "candidate_id": candidate.id,
                "candidate_name": candidate.name,
                "created_at": candidate.created_at.isoformat() if candidate.created_at else None,
                "last_login_at": candidate.last_login_at.isoformat() if candidate.last_login_at else None,
                "behavior_summary": memory.behavior_summary if memory and memory.behavior_summary else "",
                "behavior_summary_updated_at": memory.updated_at.isoformat() if memory and memory.updated_at else None,
                "stats": {
                    "interview_sessions": session_counts.get(candidate.id, 0),
                    "recent_event_count": event_count,
                    "pending_behavior_rows": pending_raw,
                    "flushed_behavior_rows": flushed_raw,
                },
                "sessions": session_payload,
            }
        )
    return {"users": result}


@app.post("/internal/summarize-behavior", tags=["Internal"], include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/internal/summarize-behavior", tags=["Internal"])
def summarize_behavior_endpoint(x_internal_secret: Optional[str] = Header(None), authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    if not _has_internal_or_admin_access(db, x_internal_secret, authorization):
        raise HTTPException(status_code=403, detail="Not authorized")
    return summarize_pending_behavior()


@app.post("/internal/cleanup-post-interview-chat", tags=["Internal"], include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/internal/cleanup-post-interview-chat", tags=["Internal"])
def cleanup_post_interview_chat_endpoint(x_internal_secret: Optional[str] = Header(None), authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    if not _has_internal_or_admin_access(db, x_internal_secret, authorization):
        raise HTTPException(status_code=403, detail="Not authorized")
    return {"deleted_chunks": cleanup_expired_chat_contexts()}


@app.post("/api/interview/prepare", tags=["Interview"], include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/interview/prepare", tags=["Interview"])
async def prepare_interview(
    file: UploadFile = File(...),
    interview_type: Optional[str] = Form("normal"),
    template_key: Optional[str] = Form(None),
    company_name: Optional[str] = Form(None),
    role_key: Optional[str] = Form(None),
    custom_title: Optional[str] = Form(None),
    custom_details: Optional[str] = Form(None),
    custom_topics_json: Optional[str] = Form(None),
    target_role: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only candidates can prepare interviews")

    template = None
    if template_key:
        template = db.query(InterviewTemplate).filter(
            InterviewTemplate.template_key == template_key,
            InterviewTemplate.is_active == "yes",
        ).first()
        if not template:
            raise HTTPException(status_code=404, detail="Active interview template not found")
        interview_type = template.interview_type
        company_name = template.company
        target_role = template.role_label

    normalized_interview_type = normalize_interview_type(interview_type, company_name)
    mode_config = get_mode_config(normalized_interview_type, company_name)
    # The remaining work includes PDF parsing and several LLM calls. All
    # database writes below use short-lived persistence helpers, so return this
    # request connection to the pool before that cold work begins.
    db.close()
    custom_topics = []
    if custom_topics_json:
        try:
            raw_topics = json_module.loads(custom_topics_json)
            if isinstance(raw_topics, list):
                difficulty_threshold = {"easy": 5, "medium": 7, "hard": 8}
                for item in raw_topics:
                    if not isinstance(item, dict):
                        continue
                    topic_name = str(item.get("name") or item.get("topic") or "").strip()
                    if not topic_name:
                        continue
                    difficulty = str(item.get("difficulty") or "medium").lower()
                    custom_topics.append(
                        {
                            "topic": topic_name,
                            "level": difficulty,
                            "difficulty": difficulty,
                            "threshold": difficulty_threshold.get(difficulty, 7),
                        }
                    )
        except Exception:
            logger.warning("[Prepare] Could not parse custom_topics_json")

    if template:
        template_config = _loads_json(template.config_json, {})
        configured_topics = template_config.get("topics") if isinstance(template_config, dict) else []
        custom_topics = []
        difficulty_threshold = {"easy": 5, "medium": 7, "hard": 8}
        for item in configured_topics or []:
            if not isinstance(item, dict):
                continue
            topic_name = str(item.get("topic") or item.get("name") or "").strip()
            if not topic_name:
                continue
            difficulty = str(item.get("difficulty") or item.get("level") or "medium").lower()
            custom_topics.append({
                "topic": topic_name,
                "level": difficulty,
                "difficulty": difficulty,
                "threshold": int(item.get("threshold") or difficulty_threshold.get(difficulty, 7)),
            })

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        resume_text = await asyncio.to_thread(extract_text_from_pdf, file_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # These two independent cold operations are safe to overlap. Neither should
    # hold the request's database session while an LLM is working.
    resume_profile, interview_context = await asyncio.gather(
        asyncio.to_thread(extract_candidate_profile, resume_text),
        asyncio.to_thread(get_candidate_interview_context, user.id),
    )
    candidate_memory = interview_context.get("candidate_memory") or {}
    behavior_summary = interview_context.get("behavior_summary") or {}
    if behavior_summary:
        candidate_memory = dict(candidate_memory or {})
        candidate_memory["behavior_summary"] = behavior_summary
    session_title = custom_title or (template.title if template else f"{normalized_interview_type.title()} Interview")
    target_skill_focus = ", ".join(
        str(item.get("topic") or item.get("name") or "").strip()
        for item in custom_topics
        if isinstance(item, dict) and str(item.get("topic") or item.get("name") or "").strip()
    )
    if not target_skill_focus and template:
        template_config = _loads_json(template.config_json, {})
        target_skill_focus = ", ".join(
            str(item.get("topic") or "").strip()
            for item in (template_config.get("topics") or [])
            if isinstance(item, dict) and str(item.get("topic") or "").strip()
        )
    job_details_for_gen = {
        "title": target_role or session_title,
        "description": custom_details or template.description if template else custom_details or "Candidate-owned interview practice session.",
        "has_job_description": bool(custom_details or (template.description if template else "")),
        # This is a target requirement signal, never the candidate's existing skills.
        "skills_required": target_skill_focus,
        "questions_to_ask": custom_details or "",
        "company": company_name,
        "role_key": role_key,
        "candidate_memory": candidate_memory,
    }

    resume_review = await asyncio.to_thread(review_resume, resume_text, job_details_for_gen, resume_profile)

    custom_interview_id = None
    if custom_title or custom_details:
        try:
            custom_interview_id = await asyncio.to_thread(
                create_custom_interview,
                candidate_id=user.id,
                title=custom_title or session_title,
                target_role=target_role,
                company=company_name,
                interview_type=normalized_interview_type,
                details={"details": custom_details or "", "topics": custom_topics},
            )
        except Exception as exc:
            logger.exception("[Prepare] Could not save custom interview")
            raise HTTPException(status_code=500, detail="Could not save custom interview setup") from exc

    if normalized_interview_type == "company":
        question_file = await asyncio.to_thread(build_company_question_file, company_name, role_key, True)
    elif normalized_interview_type != "leetcode":
        question_file = await asyncio.to_thread(generate_question_file, resume_profile, job_details_for_gen, custom_topics)
        if normalized_interview_type == "hybrid":
            question_file = ensure_hybrid_dsa_topic(question_file)
    else:
        # LeetCode mode selects its real problem below. Do not spend an LLM call
        # generating a normal-interview question plan that is never used.
        selected_dsa_difficulty = str((custom_topics[0] if custom_topics else {}).get("difficulty") or "medium").lower()
        if selected_dsa_difficulty not in {"easy", "medium", "hard"}:
            selected_dsa_difficulty = "medium"
        question_file = {
            "topics": [{
                "topic": "LeetCode DSA Round", "difficulty": selected_dsa_difficulty, "level": selected_dsa_difficulty,
                "threshold": 7, "primary_question": "Let's begin with a coding problem. Clarify the requirements, then talk through your approach before coding.",
                "round_type": "dsa", "round_key": "leetcode_dsa", "round_order": 1,
                "evaluation_focus": "Correctness, complexity, edge cases, communication, and response to hints.",
                "dsa_workspace_required": True, "dsa_workspace_ready": False,
            }],
            "flow_type": "leetcode_only", "dsa_selected_difficulty": selected_dsa_difficulty,
        }

    question_file = apply_mode_to_question_file(question_file, normalized_interview_type, mode_config)

    interview_session_id = await asyncio.to_thread(
        create_interview_session,
        candidate_id=user.id,
        interview_type=normalized_interview_type,
        company=question_file.get("company") or company_name,
        role_key=question_file.get("role_key") or role_key,
        target_role=target_role,
        session_title=session_title,
        template_id=template.id if template else None,
        custom_interview_id=custom_interview_id,
        resume_profile=resume_profile,
        question_file=question_file,
    )

    if normalized_interview_type in {"hybrid", "leetcode", "company"}:
        dsa_topic = next(
            (
                topic for topic in question_file.get("topics", [])
                if topic.get("dsa_workspace_required") or topic.get("round_type") in {"dsa", "leetcode"}
            ),
            {},
        )
        selected_dsa_difficulty = str(
            dsa_topic.get("difficulty") or dsa_topic.get("level") or question_file.get("dsa_selected_difficulty") or "medium"
        ).lower()
        if selected_dsa_difficulty not in {"easy", "medium", "hard"}:
            selected_dsa_difficulty = "medium"
        prepared_question = await asyncio.to_thread(
            dsa_session_service.select_question,
            session_id=interview_session_id,
            company=question_file.get("company") or company_name,
            difficulty=selected_dsa_difficulty,
            preferred_topics=[dsa_topic.get("topic"), dsa_topic.get("round_name")],
        )
        prepared_question_brief = await asyncio.to_thread(
            local_dsa_helper_service.analyze_question,
            prepared_question,
        )
        question_file["prepared_dsa"] = {
            "question": prepared_question,
            "question_brief": prepared_question_brief,
            "selected_difficulty": selected_dsa_difficulty,
        }
        if normalized_interview_type == "company" and prepared_question:
            prepared_title = prepared_question.get("title") or "the selected coding problem"
            dsa_topic["primary_question"] = (
                f"Let's begin the coding round with '{prepared_title}'. First clarify the requirements, "
                "then explain your approach, important edge cases, and expected complexity before coding."
            )
            for round_config in question_file.get("rounds", []):
                if round_config.get("round_key") == dsa_topic.get("round_key"):
                    round_config["primary_question"] = dsa_topic["primary_question"]
                    break
        await asyncio.to_thread(update_interview_question_file, interview_session_id, question_file)
        await asyncio.to_thread(
            log_event,
            session_id=interview_session_id,
            event_type="dsa_prepared_before_interview",
            actor="system",
            payload={
                "question_id": prepared_question.get("question_id"),
                "title": prepared_question.get("title"),
                "difficulty": selected_dsa_difficulty,
                "helper_source": prepared_question_brief.get("source"),
            },
        )

    resume_review_id = await asyncio.to_thread(
        create_resume_review,
        candidate_id=user.id,
        session_id=interview_session_id,
        target_role=target_role or session_title,
        ats_score=float(resume_review.get("ats_score", 0)),
        extracted=resume_review.get("extracted", {}),
        suggestions=resume_review.get("suggestions", []),
        raw_review=resume_review,
    )
    await asyncio.to_thread(
        log_event,
        session_id=interview_session_id,
        event_type="resume_review_attached",
        actor="system",
        payload={"resume_review_id": resume_review_id},
    )

    if enabled("INTERVIEW_V2_CONTEXT_ENABLED", True):
        question_file["interview_brief"] = build_interview_brief(resume_profile, question_file, job_details_for_gen, candidate_memory)
        try:
            question_file["interview_brief"] = await asyncio.wait_for(asyncio.to_thread(refine_interview_brief, question_file["interview_brief"]), 12)
        except asyncio.TimeoutError:
            logger.info("[Prepare] Grounded interview outline retained after planning timeout")
        await asyncio.to_thread(update_interview_question_file, interview_session_id, question_file)
    if normalized_interview_type != "leetcode" and not topic_requires_dsa((question_file.get("topics") or [{}])[0]):
        try:
            question_file["prepared_opening"] = await asyncio.wait_for(asyncio.to_thread(
                prepare_opening, question_file, resume_profile, user.name or "Candidate", candidate_memory or {}, job_details,
            ), timeout=15)
            await asyncio.to_thread(update_interview_question_file, interview_session_id, question_file)
        except (asyncio.TimeoutError, RuntimeError, ValueError):
            logger.info("[Prepare] Opening warmup unavailable; live fallback remains available")

    opening_audio = await prepare_opening_audio((question_file.get("prepared_opening") or {}).get("response_text", "")) if question_file.get("prepared_opening") else None
    closing_audio = await prepare_opening_audio(CLOSING_TEXT)
    prepared_context = {
        "resume_profile": resume_profile,
        "question_file": question_file,
        "mode_config": mode_config,
        "interview_session_id": interview_session_id,
        "resume_review": resume_review,
        "session_title": session_title,
        "target_role": target_role,
        "custom_details": custom_details or "",
        "opening_audio": opening_audio,
        "closing_audio": closing_audio,
    }
    _prepared_interviews[interview_session_id] = prepared_context
    _cache_prepared_interview(user.id, interview_session_id, prepared_context)

    return {
        "status": "ok",
        "resume_profile": resume_profile,
        "resume_review": resume_review,
        "resume_review_id": resume_review_id,
        "question_file": _candidate_question_file(question_file),
        "interview_session_id": interview_session_id,
    }


@app.websocket("/api/ws/interview/{session_id}")
@app.websocket(f"{API_V1_PREFIX}/ws/interview/{{session_id}}")
async def websocket_interview(websocket: WebSocket, session_id: int):
    runtime_owner = None
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        payload = decode_token(token)
        email = payload.get("sub")
        role = payload.get("role")
        if role != "candidate":
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        startup = await asyncio.to_thread(_load_websocket_startup, email, session_id)
        if not startup:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        candidate = startup["candidate"]
        session = startup["session"]
        if session.get("status") in {"completed", "report_generating"}:
            await websocket.accept()
            await websocket.send_text(json_module.dumps({"type": "interview_complete", "message": "This interview has already ended. Open its saved report."}))
            await websocket.close()
            return
        prepared = startup["prepared"]
        resume_profile = prepared["resume_profile"]
        question_file = prepared["question_file"]
        mode_config = prepared.get("mode_config") or question_file.get("mode_config") or {}
        resume_review = prepared.get("resume_review", {})
        cached_profile = cache_service.get_json(_candidate_profile_cache_key(candidate["id"]))
        candidate_memory = cached_profile.get("candidate_memory") if isinstance(cached_profile, dict) else None
        behavior_summary = cached_profile.get("behavior_summary") if isinstance(cached_profile, dict) else None
        if candidate_memory is None:
            interview_context = await asyncio.to_thread(get_candidate_interview_context, candidate["id"])
            candidate_memory = interview_context.get("candidate_memory") or {}
            behavior_summary = behavior_summary if behavior_summary is not None else interview_context.get("behavior_summary") or {}
        cache_service.set_json(
            _candidate_profile_cache_key(candidate["id"]),
            {
                "candidate_id": candidate["id"],
                "username": candidate["name"] or candidate["email"],
                "email": candidate["email"],
                "role": candidate["role"],
                "skills": candidate["skills"] or "",
                "experience": candidate["experience"] or "",
                "candidate_memory": candidate_memory or {},
                "behavior_summary": behavior_summary or {},
            },
            30 * 60,
        )
        if behavior_summary:
            candidate_memory = dict(candidate_memory or {})
            candidate_memory["behavior_summary"] = behavior_summary

        job_details = {
            "job_id": session["id"],
            "session_id": session["id"],
            "title": session["target_role"] or session["session_title"] or "Interview Practice",
            "description": prepared.get("custom_details") or "Candidate-owned interview practice session.",
            "skills_required": ", ".join(
                str(topic.get("topic") or topic.get("round_name") or "").strip()
                for topic in question_file.get("topics", [])
                if isinstance(topic, dict) and str(topic.get("topic") or topic.get("round_name") or "").strip()
            ),
            "questions_to_ask": "",
            "interview_mode": question_file.get("mode", "normal"),
            "interview_type": question_file.get("interview_type", question_file.get("mode", "normal")),
            "interview_session_id": session["id"],
            "company": question_file.get("company"),
            "company_display_name": question_file.get("company_display_name"),
            "role_key": question_file.get("role_key"),
            "role_label": question_file.get("role_label"),
            "rounds": question_file.get("rounds", []),
        }
        candidate_details = {
            "candidate_id": candidate["id"],
            "name": candidate["name"],
            "experience": candidate["experience"],
            "skills": candidate["skills"],
            "additional_info": "",
        }
        import uuid
        runtime_owner = await asyncio.to_thread(claim_runtime_connection, session_id, candidate["id"], str(uuid.uuid4()))
        await handle_voice_session(
            websocket,
            job_details,
            candidate_details,
            resume_profile,
            question_file,
            mode_config=mode_config,
            interview_session_id=session["id"],
            resume_review=resume_review,
            candidate_memory=candidate_memory,
            opening_audio=prepared.get("opening_audio"),
            closing_audio=prepared.get("closing_audio"),
            runtime_owner=runtime_owner,
        )
    except Exception as exc:
        logger.error("[WS] connection error: %s", exc)
        try:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        except Exception:
            pass
    finally:
        # Redis/Postgres keep reconnectable state; process-local copies must not grow forever.
        if runtime_owner and await asyncio.to_thread(is_runtime_owner, session_id, runtime_owner["connection_id"]):
            _prepared_interviews.pop(session_id, None)
            dsa_session_service.release_session(session_id)


@app.post("/api/interview/sessions/{session_id}/chat", tags=["Interview"], include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/interview/sessions/{{session_id}}/chat", tags=["Interview"])
def chat_about_interview(session_id: int, payload: InterviewChatRequest, current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only candidates can chat about their interview")
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    return answer_interview_chat(session_id, user.id, payload.question.strip())


@app.post(f"{API_V1_PREFIX}/interview/sessions/{{session_id}}/confidence", tags=["Interview"])
def save_interview_confidence(session_id: int, payload: InterviewConfidenceFeedback, current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only candidates can record their own confidence")
    if not get_session_context(session_id, candidate_id=user.id):
        raise HTTPException(status_code=404, detail="Interview session not found")
    log_event(session_id=session_id, event_type="self_reported_confidence", actor="candidate",
              payload={"confidence_after": payload.confidence_after, "scale": "1-5", "source": "self_report"})
    invalidate_post_interview_chat_context(user.id, session_id)
    return {"status": "saved"}


@app.post("/api/interview/sessions/{session_id}/finalize", tags=["Interview"], include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/interview/sessions/{{session_id}}/finalize", tags=["Interview"])
def finalize_interview(session_id: int, refresh: bool = False, current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only candidates can finalize their interview report")
    try:
        # Repeated page loads should read the saved report. A deliberate UI
        # refresh may opt in with ?refresh=true.
        result = ensure_post_interview_report(session_id, user.id, force=refresh)
    except Exception as exc:
        logger.exception("[Interview] Final report generation failed for session %s", session_id)
        result = {"status": "error", "message": f"Report generation failed: {exc}"}
    try:
        invalidate_post_interview_chat_context(user.id, session_id)
    except Exception as exc:
        logger.warning("[Interview] Could not invalidate post-interview chat context for session %s: %s", session_id, exc)
    _invalidate_candidate_home_cache(user.id)
    insights = _normalize_insights_payload(get_session_insights(session_id, user.id))
    behavior_summary = get_behavior_summary_for_candidate(user.id)
    if insights is None:
        raise HTTPException(status_code=404, detail="Interview session not found")
    insights["behavior_summary"] = behavior_summary
    insights["finalize"] = result
    return insights


@app.get("/api/interview/sessions/{session_id}/insights", tags=["Interview"], include_in_schema=False)
@app.get(f"{API_V1_PREFIX}/interview/sessions/{{session_id}}/insights", tags=["Interview"])
def get_interview_insights(session_id: int, current_user=Depends(get_current_user)):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only candidates can view interview insights")
    insights = _normalize_insights_payload(get_session_insights(session_id, user.id))
    if not insights:
        raise HTTPException(status_code=404, detail="Interview session not found")
    behavior_summary = get_behavior_summary_for_candidate(user.id)
    insights["behavior_summary"] = behavior_summary
    return insights


@app.post("/api/interview/sessions/{session_id}/resume-review/refresh", tags=["Interview"], include_in_schema=False)
@app.post(f"{API_V1_PREFIX}/interview/sessions/{{session_id}}/resume-review/refresh", tags=["Interview"])
def refresh_interview_resume_review(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    user, role = current_user
    if role != "candidate":
        raise HTTPException(status_code=403, detail="Only candidates can refresh resume guidance")
    session = db.query(InterviewSession).filter(
        InterviewSession.id == session_id,
        InterviewSession.candidate_id == user.id,
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")
    saved_review = db.query(ResumeReview).filter(
        ResumeReview.session_id == session_id,
        ResumeReview.candidate_id == user.id,
    ).order_by(ResumeReview.id.desc()).first()
    if not saved_review:
        raise HTTPException(status_code=404, detail="Saved resume evidence was not found")

    description = ""
    if session.custom_interview_id:
        custom = db.query(CustomInterview).filter(CustomInterview.id == session.custom_interview_id).first()
        custom_details = _loads_json(custom.details_json if custom else None, {})
        description = str(custom_details.get("details") or "") if isinstance(custom_details, dict) else ""
    elif session.template_id:
        template = db.query(InterviewTemplate).filter(InterviewTemplate.id == session.template_id).first()
        description = str(template.description or "") if template else ""
    question_file = _loads_json(session.question_file_json, {})
    target_focus = ", ".join(
        str(item.get("topic") or item.get("round_name") or "").strip()
        for item in (question_file.get("topics") or [])
        if isinstance(item, dict) and str(item.get("topic") or item.get("round_name") or "").strip()
    )
    review_id = saved_review.id
    review_input = {
        "title": session.target_role or session.session_title or "Interview Practice",
        "description": description,
        "skills_required": target_focus,
        "has_job_description": bool(description),
    }
    resume_profile = _loads_json(session.resume_profile_json, {})
    extracted = _loads_json(saved_review.extracted_json, {})
    # The review LLM is a cold operation. Do not keep this request's database
    # connection checked out while it runs.
    db.close()
    refreshed = review_resume(
        "",
        review_input,
        resume_profile,
        pre_extracted=extracted,
    )
    if not update_resume_review(
        session_id=session_id,
        candidate_id=user.id,
        review_id=review_id,
        ats_score=float(refreshed.get("ats_score", 0)),
        suggestions=refreshed.get("suggestions") or [],
        raw_review=refreshed,
    ):
        raise HTTPException(status_code=404, detail="Saved resume evidence was not found")
    log_event(
        session_id=session_id,
        event_type="resume_review_refreshed",
        actor="candidate",
        payload={"resume_review_id": review_id, "score_label": refreshed.get("score_label")},
    )
    try:
        invalidate_post_interview_chat_context(user.id, session_id)
    except Exception as exc:
        logger.warning("[ResumeReview] Could not invalidate chat context for session %s: %s", session_id, exc)
    insights = _normalize_insights_payload(get_session_insights(session_id, user.id))
    if not insights:
        raise HTTPException(status_code=404, detail="Interview session not found")
    insights["behavior_summary"] = get_behavior_summary_for_candidate(user.id)
    return insights


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000, ws="wsproto", log_level="info")
