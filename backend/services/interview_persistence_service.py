import json
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from sqlalchemy import func

from backend.database import SessionLocal
from backend.models import (
    CandidateMemory,
    CustomInterview,
    DsaAttempt,
    InterviewEvent,
    InterviewRound,
    InterviewSession,
    ResumeReview,
    UserBehaviorRaw,
)
from backend.services.cache_service import cache_service
from backend.services.dsa_flow_utils import candidate_execution_result

logger = logging.getLogger("interviewer.persistence")


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _loads(text: Optional[str], fallback: Any) -> Any:
    if not text:
        return fallback
    try:
        return json.loads(text)
    except Exception:
        return fallback


def create_interview_session(
    *,
    candidate_id: int,
    interview_type: str,
    company: Optional[str],
    role_key: Optional[str],
    resume_profile: Dict[str, Any],
    question_file: Dict[str, Any],
    session_title: Optional[str] = None,
    target_role: Optional[str] = None,
    template_id: Optional[int] = None,
    custom_interview_id: Optional[int] = None,
    resume_review_id: Optional[int] = None,
) -> int:
    db = SessionLocal()
    try:
        session = InterviewSession(
            candidate_id=candidate_id,
            template_id=template_id,
            custom_interview_id=custom_interview_id,
            interview_type=interview_type,
            company=company,
            role_key=role_key,
            session_title=session_title,
            target_role=target_role,
            status="prepared",
            resume_profile_json=_json(resume_profile),
            question_file_json=_json(question_file),
        )
        db.add(session)
        db.flush()

        for index, round_config in enumerate(question_file.get("rounds") or question_file.get("topics") or [], start=1):
            round_mode = round_config.get("round_mode")
            if not round_mode:
                round_type = round_config.get("round_type", "normal")
                round_mode = "leetcode" if round_type in {"dsa", "leetcode"} else "normal"
            db.add(
                InterviewRound(
                    session_id=session.id,
                    round_order=int(round_config.get("round_order") or index),
                    round_key=round_config.get("round_key") or round_config.get("topic"),
                    round_name=round_config.get("round_name") or round_config.get("topic"),
                    round_mode=round_mode,
                    status="planned",
                    summary_json=_json(
                        {
                            "evaluation_focus": round_config.get("evaluation_focus"),
                            "threshold": round_config.get("threshold"),
                        }
                    ),
                )
            )

        if resume_review_id:
            log_event(
                session_id=session.id,
                event_type="resume_review_attached",
                actor="system",
                payload={"resume_review_id": resume_review_id},
                db=db,
            )

        db.commit()
        return session.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def create_custom_interview(
    *,
    candidate_id: int,
    title: str,
    target_role: Optional[str],
    company: Optional[str],
    interview_type: str,
    details: Dict[str, Any],
) -> int:
    """Create custom setup in a short transaction; callers must not retain a request session."""
    db = SessionLocal()
    try:
        custom = CustomInterview(
            candidate_id=candidate_id,
            title=title,
            target_role=target_role,
            company=company,
            interview_type=interview_type,
            details_json=_json(details),
        )
        db.add(custom)
        db.commit()
        db.refresh(custom)
        return custom.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def mark_session_started(session_id: int) -> None:
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if session:
            session.status = "active"
            session.started_at = session.started_at or datetime.utcnow()
            db.commit()
    finally:
        db.close()


def update_interview_question_file(session_id: int, question_file: Dict[str, Any]) -> None:
    """Persist prepared question/context so the WebSocket never has to rebuild it live."""
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if session:
            session.question_file_json = _json(question_file)
            db.commit()
    finally:
        db.close()


def mark_session_complete(session_id: int, final_report: Optional[Dict[str, Any]] = None, next_action: Optional[str] = None) -> None:
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if session:
            session.status = "completed"
            session.ended_at = datetime.utcnow()
            session.next_action = next_action
            if final_report is not None:
                session.final_report_json = _json(final_report)
            db.commit()
    finally:
        db.close()


def get_candidate_interview_context(candidate_id: int) -> Dict[str, Any]:
    """Load long-lived candidate context once for interview preparation/startup."""
    db = SessionLocal()
    try:
        memory = db.query(CandidateMemory).filter(CandidateMemory.candidate_id == candidate_id).first()
        if not memory:
            return {"candidate_memory": {}, "behavior_summary": {}}
        behavior_summary = {"summary": memory.behavior_summary, "updated_at": memory.updated_at.isoformat() if memory.updated_at else None} if memory.behavior_summary else {}
        return {
            "candidate_memory": {
                "strengths": _loads(memory.strengths_json, []),
                "weaknesses": _loads(memory.weaknesses_json, []),
                "improvement_areas": _loads(memory.improvement_areas_json, []),
                "interview_count": memory.interview_count,
                "last_summary": memory.last_summary,
                "behavior_summary": memory.behavior_summary,
                "updated_at": memory.updated_at.isoformat() if memory.updated_at else None,
            },
            "behavior_summary": behavior_summary,
        }
    finally:
        db.close()


def get_session_finalization_state(session_id: int, candidate_id: int) -> Optional[Dict[str, Any]]:
    """Small report-readiness lookup used during finalization waits."""
    db = SessionLocal()
    try:
        session = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == session_id, InterviewSession.candidate_id == candidate_id)
            .first()
        )
        if not session:
            return None
        owner = db.query(InterviewEvent.id).filter(InterviewEvent.session_id == session_id,
            InterviewEvent.event_type == "runtime_connection").order_by(InterviewEvent.id.desc()).first()
        marker = (
            db.query(InterviewEvent.id)
            .filter(
                InterviewEvent.session_id == session_id,
                InterviewEvent.event_type == "websocket_closed_report_pending",
                InterviewEvent.id > (owner[0] if owner else 0),
            )
            .order_by(InterviewEvent.id.desc())
            .first()
        )
        return {
            "status": session.status,
            "has_shutdown_marker": bool(marker),
            "has_report": bool(session.final_report_json),
        }
    finally:
        db.close()


def get_chat_context_version(session_id: int, candidate_id: int) -> Optional[int]:
    """Authorize a chat request without loading the entire interview history."""
    db = SessionLocal()
    try:
        row = (
            db.query(InterviewSession.id, InterviewSession.chat_context_version)
            .filter(InterviewSession.id == session_id, InterviewSession.candidate_id == candidate_id)
            .first()
        )
        return max(1, int(row.chat_context_version or 1)) if row else None
    finally:
        db.close()


def claim_report_generation(
    session_id: int,
    candidate_id: int,
    *,
    force: bool = False,
    lease_seconds: int = 600,
) -> Dict[str, Any]:
    """Claim one report generation lease across API workers."""
    db = SessionLocal()
    try:
        session = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == session_id, InterviewSession.candidate_id == candidate_id)
            .with_for_update()
            .first()
        )
        if not session:
            return {"status": "not_found"}
        if session.final_report_json and not force:
            return {"status": "already_generated"}
        now = datetime.utcnow()
        if session.report_generation_token and session.report_generation_expires_at and session.report_generation_expires_at > now:
            return {"status": "in_progress"}
        token = uuid.uuid4().hex
        session.report_generation_token = token
        session.report_generation_expires_at = now + timedelta(seconds=max(30, lease_seconds))
        db.commit()
        return {"status": "claimed", "token": token}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def renew_report_generation_lease(session_id: int, candidate_id: int, token: str, *, lease_seconds: int = 600) -> bool:
    db = SessionLocal()
    try:
        session = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.id == session_id,
                InterviewSession.candidate_id == candidate_id,
                InterviewSession.report_generation_token == token,
            )
            .with_for_update()
            .first()
        )
        if not session:
            return False
        session.report_generation_expires_at = datetime.utcnow() + timedelta(seconds=max(30, lease_seconds))
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def save_report_if_lease_owner(
    *,
    session_id: int,
    candidate_id: int,
    token: str,
    report: Dict[str, Any],
    next_action: Optional[str] = None,
) -> bool:
    """Save only if this worker still owns the report lease."""
    db = SessionLocal()
    try:
        session = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.id == session_id,
                InterviewSession.candidate_id == candidate_id,
                InterviewSession.report_generation_token == token,
                InterviewSession.report_generation_expires_at >= datetime.utcnow(),
            )
            .with_for_update()
            .first()
        )
        if not session:
            return False
        session.status = "completed"
        session.ended_at = session.ended_at or datetime.utcnow()
        session.next_action = next_action
        session.final_report_json = _json(report)
        session.chat_context_version = max(1, int(session.chat_context_version or 1)) + 1
        session.report_generation_token = None
        session.report_generation_expires_at = None
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def release_report_generation_lease(session_id: int, candidate_id: int, token: str) -> None:
    db = SessionLocal()
    try:
        session = (
            db.query(InterviewSession)
            .filter(
                InterviewSession.id == session_id,
                InterviewSession.candidate_id == candidate_id,
                InterviewSession.report_generation_token == token,
            )
            .first()
        )
        if session:
            session.report_generation_token = None
            session.report_generation_expires_at = None
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def log_event(
    *,
    session_id: int,
    event_type: str,
    actor: str,
    payload: Dict[str, Any],
    db=None,
) -> None:
    owns_session = db is None
    db = db or SessionLocal()
    try:
        db.add(
            InterviewEvent(
                session_id=session_id,
                event_type=event_type,
                actor=actor,
                payload_json=_json(payload),
            )
        )
        if owns_session:
            db.commit()
    except Exception as exc:
        if owns_session:
            db.rollback()
        logger.warning("[Persistence] Could not log event %s for session %s: %s", event_type, session_id, exc)
    finally:
        if owns_session:
            db.close()


def save_live_state_snapshot(session_id: int, snapshot: Dict[str, Any]) -> None:
    """Persist the latest recoverable interview state as an append-only event."""
    log_event(
        session_id=session_id,
        event_type="live_state_snapshot",
        actor="system",
        payload=snapshot,
    )


def claim_runtime_connection(session_id: int, candidate_id: int, connection_id: str) -> dict:
    """Serialize connection ownership with the existing session row, no schema change."""
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id,
            InterviewSession.candidate_id == candidate_id).with_for_update().first()
        if not session or session.status in {"completed", "report_generating"}:
            raise ValueError("Interview is not available")
        owner = InterviewEvent(session_id=session_id, event_type="runtime_connection", actor="system",
            payload_json=_json({"connection_id": connection_id}))
        db.add(owner); db.flush()
        result = {"connection_id": connection_id, "connection_epoch": owner.id}
        db.commit()
        return result
    finally:
        db.close()


def _is_runtime_owner(db, session_id: int, connection_id: str) -> bool:
    owner = db.query(InterviewEvent).filter(InterviewEvent.session_id == session_id,
        InterviewEvent.event_type == "runtime_connection").order_by(InterviewEvent.id.desc()).first()
    return bool(owner and _loads(owner.payload_json, {}).get("connection_id") == connection_id)


def is_runtime_owner(session_id: int, connection_id: str) -> bool:
    db = SessionLocal()
    try:
        return _is_runtime_owner(db, session_id, connection_id)
    finally:
        db.close()


def append_owned_runtime_event(session_id: int, connection_id: str, event_type: str, actor: str, payload: dict) -> bool:
    """Stale connections cannot checkpoint, write transcripts, or request finalization."""
    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter(InterviewSession.id == session_id).with_for_update().first()
        if not session or not _is_runtime_owner(db, session_id, connection_id): return False
        if event_type == "live_state_snapshot":
            prior = db.query(InterviewEvent).filter(InterviewEvent.session_id == session_id,
                InterviewEvent.event_type == event_type).order_by(InterviewEvent.id.desc()).first()
            previous = _loads(prior.payload_json, {}) if prior else {}
            version = lambda value: (int(value.get("connection_epoch") or 0), int(value.get("revision") or 0))
            if version(payload) <= version(previous): return False
        db.add(InterviewEvent(session_id=session_id, event_type=event_type, actor=actor, payload_json=_json(payload)))
        db.commit()
        return True
    finally:
        db.close()


def get_latest_live_state_snapshot(session_id: int) -> Optional[Dict[str, Any]]:
    db = SessionLocal()
    try:
        row = (
            db.query(InterviewEvent)
            .filter(
                InterviewEvent.session_id == session_id,
                InterviewEvent.event_type == "live_state_snapshot",
            )
            .order_by(InterviewEvent.id.desc())
            .first()
        )
        return _loads(row.payload_json, {}) if row else None
    finally:
        db.close()


def update_round_progress(
    session_id: int,
    *,
    active_round_index: Optional[int],
    completed_summary: Optional[Dict[str, Any]] = None,
    connection_id: Optional[str] = None,
) -> None:
    """Synchronize durable round status with the strict runtime round order."""
    db = SessionLocal()
    try:
        if connection_id:
            db.query(InterviewSession).filter(InterviewSession.id == session_id).with_for_update().first()
            if not _is_runtime_owner(db, session_id, connection_id): return
        rows = (
            db.query(InterviewRound)
            .filter(InterviewRound.session_id == session_id)
            .order_by(InterviewRound.round_order.asc(), InterviewRound.id.asc())
            .all()
        )
        completed_key = (completed_summary or {}).get("round_key")
        completed_order = (completed_summary or {}).get("round_order")
        for index, row in enumerate(rows):
            is_completed = bool(
                completed_summary
                and (
                    (completed_key and row.round_key == completed_key)
                    or (completed_order and row.round_order == completed_order)
                )
            )
            if is_completed:
                existing = _loads(row.summary_json, {})
                row.summary_json = _json({**existing, **completed_summary})
                row.status = "completed"
                row.ended_at = row.ended_at or datetime.utcnow()
            elif active_round_index is not None and index == active_round_index and row.status != "completed":
                row.status = "active"
            elif row.status == "active" and index != active_round_index:
                row.status = "planned"
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def create_resume_review(
    *,
    candidate_id: int,
    session_id: Optional[int] = None,
    target_role: str,
    ats_score: float,
    extracted: Dict[str, Any],
    suggestions: list[str],
    raw_review: Dict[str, Any],
) -> int:
    db = SessionLocal()
    try:
        review = ResumeReview(
            candidate_id=candidate_id,
            session_id=session_id,
            target_role=target_role,
            ats_score=ats_score,
            extracted_json=_json(extracted),
            suggestions_json=_json(suggestions),
            raw_review_json=_json(raw_review),
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        return review.id
    finally:
        db.close()


def update_resume_review(
    *,
    session_id: int,
    candidate_id: int,
    review_id: int,
    ats_score: float,
    suggestions: list[str],
    raw_review: Dict[str, Any],
) -> bool:
    """Persist a regenerated review in a short transaction and version chat evidence."""
    db = SessionLocal()
    try:
        session = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == session_id, InterviewSession.candidate_id == candidate_id)
            .first()
        )
        review = (
            db.query(ResumeReview)
            .filter(ResumeReview.id == review_id, ResumeReview.session_id == session_id, ResumeReview.candidate_id == candidate_id)
            .first()
        )
        if not session or not review:
            return False
        review.ats_score = ats_score
        review.suggestions_json = _json(suggestions)
        review.raw_review_json = _json(raw_review)
        session.chat_context_version = max(1, int(session.chat_context_version or 1)) + 1
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def upsert_dsa_attempt(
    *,
    session_id: int,
    question: Dict[str, Any],
    language: str = "python",
    code_snapshot: Optional[str] = None,
    explanation: Optional[str] = None,
) -> int:
    db = SessionLocal()
    try:
        attempt = (
            db.query(DsaAttempt)
            .filter(DsaAttempt.session_id == session_id, DsaAttempt.status == "active")
            .order_by(DsaAttempt.id.desc())
            .first()
        )
        if not attempt:
            attempt = DsaAttempt(
                session_id=session_id,
                question_id=str(question.get("question_id") or ""),
                question_title=question.get("title") or "Coding Problem",
                language=language,
                status="active",
            )
            db.add(attempt)
        if code_snapshot is not None:
            attempt.code_snapshot = code_snapshot
        if explanation is not None:
            attempt.explanation = explanation
        db.commit()
        db.refresh(attempt)
        return attempt.id
    finally:
        db.close()


def record_dsa_execution(
    *,
    session_id: int,
    code: str,
    explanation: str,
    result: Dict[str, Any],
    language: str,
    code_revision: str,
    submit: bool = False,
    submit_reserved: bool = False,
) -> None:
    """Persist execution state and audit event atomically."""
    db = SessionLocal()
    try:
        attempt = (
            db.query(DsaAttempt)
            .filter(DsaAttempt.session_id == session_id)
            .order_by((DsaAttempt.status == "active").desc(), DsaAttempt.id.desc())
            .first()
        )
        if attempt:
            attempt.language = language
            attempt.code_snapshot = code
            attempt.explanation = explanation
            attempt.run_count = (attempt.run_count or 0) + 1
            if submit and not submit_reserved:
                attempt.submit_count = (attempt.submit_count or 0) + 1
            attempt.last_result_json = _json(result)
            if submit and result.get("all_passed"):
                attempt.status = "submitted"
        log_event(
            session_id=session_id,
            event_type="submit_code" if submit else "run_code",
            actor="candidate",
            payload={
                "language": language,
                "code_revision": code_revision,
                "code_chars": len(code or ""),
                "code": (code or "")[-6000:],
                "explanation": (explanation or "")[-1500:],
                "result": result,
            },
            db=db,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def save_dsa_snapshot(
    *,
    session_id: int,
    question: Dict[str, Any],
    language: str,
    code_snapshot: str,
    explanation: str,
    code_revision: str,
) -> None:
    """Save an attempt update and its evidence event in one transaction."""
    db = SessionLocal()
    try:
        attempt = (
            db.query(DsaAttempt)
            .filter(DsaAttempt.session_id == session_id)
            .order_by((DsaAttempt.status == "active").desc(), DsaAttempt.id.desc())
            .first()
        )
        if not attempt:
            attempt = DsaAttempt(
                session_id=session_id,
                question_id=str(question.get("question_id") or ""),
                question_title=question.get("title") or "Coding Problem",
                language=language,
                status="active",
            )
            db.add(attempt)
        attempt.language = language
        attempt.code_snapshot = code_snapshot
        attempt.explanation = explanation
        log_event(
            session_id=session_id,
            event_type="code_snapshot",
            actor="candidate",
            payload={
                "language": language,
                "code_revision": code_revision,
                "code_chars": len(code_snapshot or ""),
                "explanation_chars": len(explanation or ""),
                "code": (code_snapshot or "")[-6000:],
                "explanation": (explanation or "")[-1500:],
            },
            db=db,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_dsa_submit_count(session_id: int) -> int:
    db = SessionLocal()
    try:
        total = (
            db.query(func.coalesce(func.sum(DsaAttempt.submit_count), 0))
            .filter(DsaAttempt.session_id == session_id)
            .scalar()
        )
        return int(total or 0)
    finally:
        db.close()


def reserve_dsa_submit(session_id: int, *, limit: int) -> Dict[str, Any]:
    """Atomically consume one session-wide submit slot before calling the executor."""
    db = SessionLocal()
    try:
        interview = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == session_id)
            .with_for_update()
            .first()
        )
        if not interview:
            return {"reserved": False, "submit_count": 0, "reason": "session_not_found"}
        submit_count = int(
            db.query(func.coalesce(func.sum(DsaAttempt.submit_count), 0))
            .filter(DsaAttempt.session_id == session_id)
            .scalar()
            or 0
        )
        if submit_count >= limit:
            return {"reserved": False, "submit_count": submit_count, "reason": "limit_reached"}
        attempt = (
            db.query(DsaAttempt)
            .filter(DsaAttempt.session_id == session_id)
            .order_by((DsaAttempt.status == "active").desc(), DsaAttempt.id.desc())
            .first()
        )
        if not attempt:
            attempt = DsaAttempt(
                session_id=session_id,
                question_title="Coding Problem",
                language="python",
                status="active",
            )
            db.add(attempt)
            db.flush()
        attempt.submit_count = int(attempt.submit_count or 0) + 1
        db.commit()
        return {"reserved": True, "submit_count": submit_count + 1}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_session_context(session_id: int, candidate_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    db = SessionLocal()
    try:
        query = db.query(InterviewSession).filter(InterviewSession.id == session_id)
        if candidate_id is not None:
            query = query.filter(InterviewSession.candidate_id == candidate_id)
        session = query.first()
        if not session:
            return None
        events = (
            db.query(InterviewEvent)
            .filter(InterviewEvent.session_id == session_id)
            .order_by(InterviewEvent.id.asc())
            .all()
        )
        attempts = (
            db.query(DsaAttempt)
            .filter(DsaAttempt.session_id == session_id)
            .order_by(DsaAttempt.id.asc())
            .all()
        )
        resume_review = (
            db.query(ResumeReview)
            .filter(ResumeReview.session_id == session_id, ResumeReview.candidate_id == session.candidate_id)
            .order_by(ResumeReview.id.desc())
            .first()
        )
        if not resume_review:
            resume_review = (
                db.query(ResumeReview)
                .filter(ResumeReview.candidate_id == session.candidate_id)
                .order_by(ResumeReview.id.desc())
                .first()
            )
        behavior_rows = (
            db.query(UserBehaviorRaw)
            .filter(UserBehaviorRaw.session_id == session_id, UserBehaviorRaw.candidate_id == session.candidate_id)
            .order_by(UserBehaviorRaw.created_at.asc())
            .all()
        )
        return {
            "session": {
                "id": session.id,
                "candidate_id": session.candidate_id,
                "template_id": session.template_id,
                "custom_interview_id": session.custom_interview_id,
                "interview_type": session.interview_type,
                "company": session.company,
                "role_key": session.role_key,
                "target_role": session.target_role,
                "session_title": session.session_title,
                "status": session.status,
                "next_action": session.next_action,
                "resume_profile": _loads(session.resume_profile_json, {}),
                "question_file": _loads(session.question_file_json, {}),
                "final_report": _loads(session.final_report_json, {}),
            },
            "resume_review": {
                "ats_score": resume_review.ats_score,
                "target_role": resume_review.target_role,
                "extracted": _loads(resume_review.extracted_json, {}),
                "suggestions": _loads(resume_review.suggestions_json, []),
                "raw_review": _loads(resume_review.raw_review_json, {}),
                "created_at": resume_review.created_at.isoformat() if resume_review.created_at else None,
            }
            if resume_review
            else None,
            "events": [
                {
                    "event_type": event.event_type,
                    "actor": event.actor,
                    "payload": _loads(event.payload_json, {}),
                    "created_at": event.created_at.isoformat(),
                }
                for event in events
            ],
            "behavior_observations": [
                {
                    "observation_type": row.observation_type,
                    "raw_text": row.raw_text,
                    "structured": _loads(row.structured_json, {}),
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in behavior_rows
            ],
            "dsa_attempts": [
                {
                    "question_id": attempt.question_id,
                    "question_title": attempt.question_title,
                    "language": attempt.language,
                    "code_snapshot": attempt.code_snapshot,
                    "explanation": attempt.explanation,
                    "run_count": attempt.run_count,
                    "submit_count": attempt.submit_count,
                    "status": attempt.status,
                    "last_result": _loads(attempt.last_result_json, {}),
                }
                for attempt in attempts
            ],
        }
    finally:
        db.close()


def get_session_insights(session_id: int, candidate_id: int) -> Optional[Dict[str, Any]]:
    db = SessionLocal()
    try:
        session = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == session_id, InterviewSession.candidate_id == candidate_id)
            .first()
        )
        if not session:
            return None
        resume_review = (
            db.query(ResumeReview)
            .filter(ResumeReview.session_id == session_id, ResumeReview.candidate_id == candidate_id)
            .order_by(ResumeReview.id.desc())
            .first()
        )
        if not resume_review:
            resume_review = (
                db.query(ResumeReview)
                .filter(ResumeReview.candidate_id == candidate_id)
                .order_by(ResumeReview.id.desc())
                .first()
            )
        attempts = (
            db.query(DsaAttempt)
            .filter(DsaAttempt.session_id == session_id)
            .order_by(DsaAttempt.id.asc())
            .all()
        )
        final_report = _loads(session.final_report_json, {})
        confidence_event = db.query(InterviewEvent).filter(InterviewEvent.session_id == session_id,
            InterviewEvent.event_type == "self_reported_confidence").order_by(InterviewEvent.id.desc()).first()
        if confidence_event and isinstance(final_report, dict):
            feedback = _loads(confidence_event.payload_json, {})
            final_report["self_reported_confidence"] = {**(final_report.get("self_reported_confidence") or {}),
                "after": feedback.get("confidence_after"), "source": "self_report", "scale": "1-5"}
        return {
            "session": {
                "id": session.id,
                "title": session.session_title,
                "target_role": session.target_role,
                "interview_type": session.interview_type,
                "company": session.company,
                "status": session.status,
                "final_report": final_report,
            },
            "resume_review": {
                "ats_score": resume_review.ats_score,
                "target_role": resume_review.target_role,
                "extracted": _loads(resume_review.extracted_json, {}),
                "suggestions": _loads(resume_review.suggestions_json, []),
                "raw_review": _loads(resume_review.raw_review_json, {}),
                "created_at": resume_review.created_at.isoformat() if resume_review.created_at else None,
            }
            if resume_review
            else None,
            "dsa_attempts": [
                {
                    "question_id": attempt.question_id,
                    "question_title": attempt.question_title,
                    "language": attempt.language,
                    "run_count": attempt.run_count,
                    "submit_count": attempt.submit_count,
                    "status": attempt.status,
                    "last_result": candidate_execution_result(
                        _loads(attempt.last_result_json, {}),
                        submit=int(attempt.submit_count or 0) > 0,
                    ),
                }
                for attempt in attempts
            ],
        }
    finally:
        db.close()


def get_recent_completed_reports(candidate_id: int, *, exclude_session_id: int | None = None) -> list[dict]:
    """Bounded candidate-owned history; never scan all transcripts on the live path."""
    db = SessionLocal()
    try:
        query = db.query(InterviewSession).filter(InterviewSession.candidate_id == candidate_id,
            InterviewSession.status == "completed", InterviewSession.final_report_json.isnot(None))
        if exclude_session_id is not None:
            query = query.filter(InterviewSession.id != exclude_session_id)
        return [{"session_id": row.id, "created_at": row.created_at.isoformat() if row.created_at else None,
            "report": _loads(row.final_report_json, {})} for row in query.order_by(InterviewSession.id.desc()).limit(5).all()]
    finally:
        db.close()


def update_candidate_memory(candidate_id: int, report: Dict[str, Any], *, increment_interview_count: bool = True) -> None:
    db = SessionLocal()
    try:
        memory = db.query(CandidateMemory).filter(CandidateMemory.candidate_id == candidate_id).first()
        if not memory:
            memory = CandidateMemory(candidate_id=candidate_id)
            db.add(memory)
        strengths = report.get("strengths") or []
        weaknesses = report.get("weaknesses") or []
        memory.strengths_json = _json(strengths)
        memory.weaknesses_json = _json(weaknesses)
        actions = [str(item.get("action") or item.get("practice_task") or item.get("recommendation") or "").strip()
                   for item in report.get("top_improvements") or [] if isinstance(item, dict)]
        memory.improvement_areas_json = _json([action for action in actions if action] or weaknesses)
        if increment_interview_count:
            memory.interview_count = (memory.interview_count or 0) + 1
        memory.last_summary = report.get("summary", "")
        db.commit()
        cache_service.delete(cache_service.key("candidate", candidate_id, "profile"))
    finally:
        db.close()


def get_candidate_memory(candidate_id: int) -> Dict[str, Any]:
    db = SessionLocal()
    try:
        memory = db.query(CandidateMemory).filter(CandidateMemory.candidate_id == candidate_id).first()
        if not memory:
            return {}
        recent_evidence = []
        prior_sessions = db.query(InterviewSession).filter(InterviewSession.candidate_id == candidate_id,
            InterviewSession.status == "completed", InterviewSession.final_report_json.isnot(None)).order_by(InterviewSession.id.desc()).limit(3).all()
        for prior in prior_sessions:
            report = _loads(prior.final_report_json, {})
            if not isinstance(report, dict) or report.get("report_status") != "ready" or not report.get("evidence_profile"):
                continue
            recent_evidence.append({"session_id": prior.id, "date": prior.created_at.isoformat() if prior.created_at else None,
                "answer_evidence": [{"topic_or_question": r.get("question"), "actual_excerpt": r.get("candidate_answer_excerpt"),
                    "gap": r.get("mistake_or_gap"), "source_ref": r.get("evidence_ref")} for r in (report.get("answer_review") or [])[:3]],
                "practice_actions": (report.get("top_improvements") or [])[:3]})
        return {
            "strengths": _loads(memory.strengths_json, []),
            "weaknesses": _loads(memory.weaknesses_json, []),
            "improvement_areas": _loads(memory.improvement_areas_json, []),
            "interview_count": memory.interview_count,
            "last_summary": memory.last_summary,
            "behavior_summary": memory.behavior_summary,
            "recent_interview_evidence": recent_evidence,
            "updated_at": memory.updated_at.isoformat() if memory.updated_at else None,
        }
    finally:
        db.close()
