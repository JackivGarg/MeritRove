import logging
import os
import time
from typing import Any, Dict, List, Optional

from backend.database import SessionLocal
from backend.models import Candidate, InterviewSession
from backend.services.behavior_insight_service import append_behavior_raw
from backend.services.dsa_flow_utils import candidate_execution_result
from backend.services.evaluation_service import evaluation_service
from backend.services.interview_persistence_service import (
    get_session_context,
    claim_report_generation,
    get_session_finalization_state,
    log_event,
    release_report_generation_lease,
    renew_report_generation_lease,
    save_report_if_lease_owner,
    update_candidate_memory,
    get_recent_completed_reports,
)
from backend.services.interview_progress import evidence_profile, compare_progress
from backend.services.delivery_coaching import add_delivery_coaching
from backend.services.interview_context_v2 import coverage_report

logger = logging.getLogger("interviewer.post_report")


def _wait_for_live_persistence(session_id: int, candidate_id: int) -> Dict[str, Any]:
    """Wait using a narrow status lookup, then load full evidence only once."""
    try:
        timeout_seconds = float(os.environ.get("REPORT_FINALIZATION_WAIT_SECONDS", "12"))
    except ValueError:
        timeout_seconds = 12.0
    deadline = time.time() + max(0.0, timeout_seconds)
    state = get_session_finalization_state(session_id, candidate_id)
    while state and time.time() < deadline:
        if state["has_shutdown_marker"] or state["status"] in {"completed", "report_generating"}:
            break
        if state["status"] == "prepared":
            break
        time.sleep(0.5)
        state = get_session_finalization_state(session_id, candidate_id)
    return get_session_context(session_id, candidate_id=candidate_id) or {} if state else {}


def _event_transcript(context: Dict[str, Any]) -> List[Dict[str, str]]:
    transcript: List[Dict[str, str]] = []
    answers_by_id: dict[str, int] = {}
    for event in context.get("events", []):
        event_type = event.get("event_type")
        payload = event.get("payload") or {}
        text = (payload.get("text") or "").strip()
        if not text:
            continue
        if event_type == "user_text":
            answer_id = payload.get("answer_id") or f"A{len(answers_by_id) + 1}"
            row = {"role": "user", "content": payload.get("amended_answer_text") or text, "answer_id": answer_id}
            if answer_id in answers_by_id:
                transcript[answers_by_id[answer_id]] = row
            else:
                answers_by_id[answer_id] = len(transcript)
                transcript.append(row)
        elif event_type == "ai_text":
            transcript.append({"role": "assistant", "content": text})
    return transcript


def _has_enough_report_signal(context: Dict[str, Any], transcript: List[Dict[str, str]]) -> bool:
    return _report_readiness(context, transcript)["ready"]


def _live_evaluation_notes(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    notes: List[Dict[str, Any]] = []
    for event in context.get("events") or []:
        payload = event.get("payload") or {}
        if event.get("event_type") in {"evaluation_notes_saved", "websocket_closed_report_pending"}:
            value = payload.get("evaluation_notes") or []
            if isinstance(value, list):
                notes.extend(item for item in value if isinstance(item, dict))
    # Shutdown/checkpoint exports can repeat the same note. Keep the latest
    # accepted version of each answer without changing its stable reference.
    unique = {}
    for index, note in enumerate(notes):
        unique[note.get("answer_id") or f"legacy_{index}"] = note
    return list(unique.values())


def _report_readiness(context: Dict[str, Any], transcript: List[Dict[str, str]]) -> Dict[str, Any]:
    candidate_turns = [item for item in transcript if item.get("role") == "user"]
    substantial_turns = [item for item in candidate_turns if len((item.get("content") or "").split()) >= 8]
    interviewer_turns = [item for item in transcript if item.get("role") == "assistant"]
    total_candidate_words = sum(len((item.get("content") or "").split()) for item in candidate_turns)
    attempts = context.get("dsa_attempts") or []
    has_code = any((attempt.get("code_snapshot") or "").strip() for attempt in attempts)
    dsa = _dsa_evidence(context)
    executions = dsa.get("execution_history") or []
    live_notes = _live_evaluation_notes(context)

    conversational_ready = len(substantial_turns) >= 3 and len(interviewer_turns) >= 2 and total_candidate_words >= 35
    graded_ready = len(live_notes) >= 2 and bool(candidate_turns)
    dsa_ready = has_code and bool(executions)
    ready = conversational_ready or graded_ready or dsa_ready
    return {
        "ready": ready,
        "candidate_turns": len(candidate_turns),
        "substantial_candidate_turns": len(substantial_turns),
        "interviewer_turns": len(interviewer_turns),
        "candidate_words": total_candidate_words,
        "live_evaluation_notes": len(live_notes),
        "has_code": has_code,
        "execution_events": len(executions),
        "reason": "Evidence threshold met." if ready else "Complete at least three substantial answers, or finish a coding attempt with an execution result.",
    }


def _report_is_ready(report: Any) -> bool:
    if not isinstance(report, dict):
        return False
    if report.get("report_status") == "ready":
        return True
    return report.get("verdict") in {"Strong Performance", "Interview Ready", "Needs Practice", "Significant Gaps"} and any(
        isinstance(report.get(key), (int, float))
        for key in ("technical_score", "behavioral_score", "confidence_score")
    )


def _dsa_evidence(context: Dict[str, Any]) -> Dict[str, Any]:
    code_progress: List[Dict[str, Any]] = []
    execution_history: List[Dict[str, Any]] = []
    interventions: List[Dict[str, Any]] = []
    observer_observations: List[Dict[str, Any]] = []
    for event in context.get("events", []):
        event_type = event.get("event_type")
        payload = event.get("payload") or {}
        timestamp = event.get("created_at")
        if event_type == "code_snapshot":
            code_progress.append(
                {
                    "created_at": timestamp,
                    "code_revision": payload.get("code_revision"),
                    "language": payload.get("language"),
                    "code_chars": payload.get("code_chars"),
                    "explanation": payload.get("explanation"),
                }
            )
        elif event_type in {"run_code", "submit_code"}:
            result = payload.get("result") or {}
            public_result = candidate_execution_result(result, submit=event_type == "submit_code")
            execution_history.append(
                {
                    "created_at": timestamp,
                    "action": "submit" if event_type == "submit_code" else "run",
                    "code_revision": payload.get("code_revision"),
                    "language": payload.get("language"),
                    "status": public_result.get("status"),
                    "all_passed": public_result.get("all_passed"),
                    "message": public_result.get("message"),
                    "results": (public_result.get("results") or [])[:5],
                    "submit_count": public_result.get("submit_count"),
                }
            )
        elif event_type == "dsa_planner_decision":
            interventions.append(
                {
                    "created_at": timestamp,
                    "trigger": payload.get("trigger"),
                    "action": payload.get("action"),
                    "code_revision": payload.get("code_revision"),
                    "decision": payload.get("decision") or {},
                }
            )
        elif event_type == "dsa_observer_analysis":
            observer_observations.append(
                {
                    "created_at": timestamp,
                    "code_revision": payload.get("code_revision"),
                    "analysis": payload.get("analysis") or {},
                }
            )
    return {
        "execution_history": execution_history[-20:],
        "attempts": (context.get("dsa_attempts") or [])[-5:],
        "code_progress": code_progress[-20:],
        "observer_observations": observer_observations[-20:],
        "planner_interventions": interventions[-20:],
    }


def _session_context_sections(context: Dict[str, Any]) -> Dict[str, Any]:
    session = context.get("session") or {}
    resume_review = context.get("resume_review") or {}
    question_file = session.get("question_file") or {}
    topics = question_file.get("topics") if isinstance(question_file, dict) else []
    behavior_observations = context.get("behavior_observations") or []
    shutdown = next((e.get("payload") or {} for e in reversed(context.get("events") or [])
        if e.get("event_type") == "websocket_closed_report_pending"), {})
    preferences = shutdown.get("interview_preferences") or next((e.get("payload", {}).get("interview_preferences") or {}
        for e in reversed(context.get("events") or []) if e.get("event_type") == "session_started"), {})
    confidence = next((e.get("payload") or {} for e in reversed(context.get("events") or [])
        if e.get("event_type") == "self_reported_confidence"), {})
    dsa_attempts = []
    for attempt in context.get("dsa_attempts") or []:
        public_attempt = dict(attempt)
        public_attempt["last_result"] = candidate_execution_result(
            attempt.get("last_result") or {},
            submit=int(attempt.get("submit_count") or 0) > 0,
        )
        dsa_attempts.append(public_attempt)
    return {
        "dsa_evidence": _dsa_evidence(context),
        "dsa_attempts": dsa_attempts[-5:],
        "resume_review": resume_review,
        "behavior_observations": behavior_observations[-12:],
        "evaluation_notes": _live_evaluation_notes(context),
        "topic_coverage": shutdown.get("topic_coverage") or {},
        "interview_brief": shutdown.get("interview_brief") or question_file.get("interview_brief") or {},
        "conversation_ledger": shutdown.get("conversation_ledger") or {},
        "time_budget": shutdown.get("time_budget") or {},
        "delivery_observations": shutdown.get("delivery_observations") or [] if preferences.get("delivery_coaching") else [],
        "interview_preferences": preferences,
        "self_reported_confidence": {"before": preferences.get("confidence_before"), "after": confidence.get("confidence_after"), "scale": "1-5", "source": "self_report"},
        "question_topics": [
            {
                "topic": topic.get("topic") or topic.get("round_name"),
                "difficulty": topic.get("difficulty") or topic.get("level"),
                "primary_question": topic.get("primary_question") or topic.get("question"),
            }
            for topic in (topics or [])
            if isinstance(topic, dict)
        ],
    }


def _fallback_topic_breakdown(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    session = context.get("session") or {}
    question_file = session.get("question_file") or {}
    topics = question_file.get("topics") if isinstance(question_file, dict) else []
    observations = context.get("behavior_observations") or []
    rows: List[Dict[str, Any]] = []
    for topic in topics or []:
        if not isinstance(topic, dict):
            continue
        topic_name = topic.get("topic") or topic.get("round_name")
        related = [
            item.get("raw_text", "")
            for item in observations
            if topic_name and topic_name.lower() in str(item.get("raw_text", "")).lower()
        ]
        rows.append(
            {
                "topic": topic_name or "Interview topic",
                "score": None,
                "reasoning": related[0] if related else "Covered in the planned interview flow; detailed score needs stronger transcript evidence.",
            }
        )
    return rows[:8]


def _normalize_report_for_display(report: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    def to_text(value: Any) -> str:
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, dict):
            category = value.get("category") or value.get("topic") or value.get("type")
            evidence = value.get("evidence") or value.get("observation") or value.get("summary") or value.get("text")
            if category and evidence:
                return f"{category}: {evidence}".strip()
            if evidence:
                return str(evidence).strip()
            return "; ".join(f"{k}: {v}" for k, v in value.items() if v)
        if isinstance(value, list):
            return "; ".join(to_text(item) for item in value if to_text(item))
        if value is None:
            return ""
        return str(value).strip()

    def to_list(value: Any) -> List[str]:
        if isinstance(value, list):
            items = [to_text(item) for item in value]
        elif value:
            items = [to_text(value)]
        else:
            items = []
        return [item for item in items if item][:8]

    report = report if isinstance(report, dict) else {}
    behavior = context.get("behavior_observations") or []
    resume_review = context.get("resume_review") or {}
    raw_resume = resume_review.get("raw_review") if isinstance(resume_review, dict) else {}
    raw_resume = raw_resume if isinstance(raw_resume, dict) else {}

    strengths = to_list(report.get("strengths"))
    weaknesses = to_list(report.get("weaknesses"))
    for observation in behavior[-8:]:
        structured = observation.get("structured") if isinstance(observation, dict) else {}
        if isinstance(structured, dict):
            strengths.extend(to_list(structured.get("pros"))[:2])
            weaknesses.extend(to_list(structured.get("cons"))[:2])
    report["strengths"] = list(dict.fromkeys(strengths))[:6]
    report["weaknesses"] = list(dict.fromkeys(weaknesses))[:6]
    report["summary"] = to_text(report.get("summary")) or "Report generated from saved transcript, resume review, and live interview observations."
    if raw_resume:
        report["resume_summary"] = to_text(raw_resume.get("summary"))
        report["resume_action_items"] = {
            "what_to_add": to_list(raw_resume.get("what_to_add")),
            "what_to_remove": to_list(raw_resume.get("what_to_remove")),
            "what_to_shorten": to_list(raw_resume.get("what_to_shorten")),
            "keyword_gaps": to_list(raw_resume.get("keyword_gaps")),
        }
    if not isinstance(report.get("per_topic_breakdown"), list) or not report.get("per_topic_breakdown"):
        report["per_topic_breakdown"] = _fallback_topic_breakdown(context)
    if not isinstance(report.get("roundwise_analysis"), list):
        report["roundwise_analysis"] = []
    sections = _session_context_sections(context)
    if sections.get("interview_brief"):
        report["coverage_review"] = coverage_report(sections["interview_brief"], sections.get("topic_coverage") or {}, sections.get("conversation_ledger") or {})
        report["time_budget"] = sections.get("time_budget") or {}
    return report


def _grounded_fallback_report(context: Dict[str, Any], transcript: List[Dict[str, str]]) -> Dict[str, Any]:
    sections = _session_context_sections(context)
    behavior = sections.get("behavior_observations") or []
    resume_review = sections.get("resume_review") or {}
    raw_resume = resume_review.get("raw_review") if isinstance(resume_review, dict) else {}
    raw_resume = raw_resume if isinstance(raw_resume, dict) else {}

    strengths: List[str] = []
    weaknesses: List[str] = []
    for observation in behavior[-10:]:
        structured = observation.get("structured") if isinstance(observation, dict) else {}
        if isinstance(structured, dict):
            strengths.extend(str(item) for item in (structured.get("pros") or []) if item)
            weaknesses.extend(str(item) for item in (structured.get("cons") or []) if item)
        elif observation.get("raw_text"):
            strengths.append(str(observation.get("raw_text")))

    if raw_resume.get("strengths"):
        strengths.extend(str(item) for item in raw_resume.get("strengths")[:3])
    if raw_resume.get("interview_resume_risks"):
        weaknesses.extend(str(item) for item in raw_resume.get("interview_resume_risks")[:3])

    dsa_evidence = sections.get("dsa_evidence") or {}
    execution_history = dsa_evidence.get("execution_history") or []
    attempts = dsa_evidence.get("attempts") or []
    passing_submit = next(
        (item for item in reversed(execution_history) if item.get("action") == "submit" and item.get("all_passed")),
        None,
    )
    passing_run = next((item for item in reversed(execution_history) if item.get("all_passed")), None)
    failed_runs = [item for item in execution_history if not item.get("all_passed")]
    if passing_submit:
        strengths.append("Final DSA submission passed the recorded evaluation checks.")
    elif passing_run:
        strengths.append("The DSA solution passed the recorded sample Run checks.")
    if failed_runs and (passing_submit or passing_run):
        strengths.append("Iterated from an earlier failing execution to a passing result.")
    if attempts and any((attempt.get("code_snapshot") or "").strip() for attempt in attempts):
        strengths.append("Produced a concrete implementation in the coding workspace.")
    dsa_summary = ""
    if execution_history:
        final_execution = execution_history[-1]
        dsa_summary = (
            f" Recorded DSA evidence includes {len(execution_history)} execution event(s); "
            f"the latest {final_execution.get('action')} status was {final_execution.get('status')} "
            f"with all_passed={bool(final_execution.get('all_passed'))}."
        )

    return {
        "technical_score": None,
        "behavioral_score": None,
        "confidence_score": None,
        "metric_evidence": {
            "technical": {"score": None, "reason": "No reliable evaluator score was available.", "evidence": []},
            "behavioral": {"score": None, "reason": "No reliable evaluator score was available.", "evidence": []},
            "confidence": {"score": None, "reason": "No reliable evaluator score was available.", "evidence": []},
        },
        "summary": (
            "The primary evaluator could not complete a full scored report, so this fallback report is grounded "
            "in the saved transcript, 90-second behavior observations, resume review, and planned topics. "
            "Regenerate later for a fully scored evaluator report."
            f"{dsa_summary}"
        ),
        "strengths": list(dict.fromkeys(strengths))[:6],
        "weaknesses": list(dict.fromkeys(weaknesses))[:6],
        "verdict": "Evidence Limited",
        "roundwise_analysis": [],
        "per_topic_breakdown": _fallback_topic_breakdown(context),
        "answer_review": [],
        "top_improvements": [],
        "resume_summary": raw_resume.get("summary"),
        "resume_action_items": {
            "what_to_add": raw_resume.get("what_to_add") or [],
            "what_to_remove": raw_resume.get("what_to_remove") or [],
            "what_to_shorten": raw_resume.get("what_to_shorten") or [],
            "keyword_gaps": raw_resume.get("keyword_gaps") or [],
        },
    }


def ensure_post_interview_report(session_id: int, candidate_id: int, *, force: bool = False) -> Dict[str, Any]:
    """Generate the cold-path report if the websocket shutdown did not finish it yet."""
    context = _wait_for_live_persistence(session_id, candidate_id)
    if not context:
        return {"status": "not_found", "message": "Interview session was not found."}

    session = context.get("session", {})
    transcript = _event_transcript(context)
    readiness = _report_readiness(context, transcript)
    event_types = {event.get("event_type") for event in context.get("events") or []}
    events = context.get("events") or []
    owner_position = max((i for i, event in enumerate(events) if event.get("event_type") == "runtime_connection"), default=-1)
    current_shutdown = any(event.get("event_type") == "websocket_closed_report_pending" for event in events[owner_position + 1:])
    interview_has_ended = session.get("status") == "completed" or current_shutdown
    existing_context_report = session.get("final_report") or {}

    # A report request must never end an interview that is still in progress.
    if not interview_has_ended:
        return {
            "status": "interview_in_progress",
            "message": "End the interview before generating the final report.",
            "evidence": readiness,
        }

    claim = claim_report_generation(session_id, candidate_id, force=force)
    if claim["status"] == "not_found":
        return {"status": "not_found", "message": "Interview session was not found."}
    if claim["status"] == "already_generated":
        return {"status": "already_generated", "message": "Post-interview report already exists."}
    if claim["status"] == "in_progress":
        return {"status": "in_progress", "message": "Post-interview report generation is already in progress."}
    lease_token = claim["token"]

    db = SessionLocal()
    had_existing_report = False
    try:
        candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
        interview = (
            db.query(InterviewSession)
            .filter(InterviewSession.id == session_id, InterviewSession.candidate_id == candidate_id)
            .first()
        )
        if not candidate or not interview:
            release_report_generation_lease(session_id, candidate_id, lease_token)
            return {"status": "not_found", "message": "Interview session was not found."}
        # InterviewSession persists the report JSON in final_report_json.
        # Checking a non-existent final_report attribute prevented every report from generating.
        had_existing_report = bool(interview.final_report_json)
        if had_existing_report and not force:
            release_report_generation_lease(session_id, candidate_id, lease_token)
            return {"status": "already_generated", "message": "Post-interview report already exists."}

        question_file = context.get("session", {}).get("question_file") or {}
        target_focus = ", ".join(
            str(topic.get("topic") or topic.get("round_name") or "").strip()
            for topic in (question_file.get("topics") or [])
            if isinstance(topic, dict) and str(topic.get("topic") or topic.get("round_name") or "").strip()
        )

        job_details = {
            "job_id": interview.id,
            "title": interview.target_role or interview.session_title or "Interview Practice",
            "skills_required": target_focus,
            "interview_mode": interview.interview_type,
            "company": interview.company,
            "role_key": interview.role_key,
        }
        candidate_details = {
            "candidate_id": candidate.id,
            "name": candidate.name,
            "skills": candidate.skills,
            "experience": candidate.experience,
        }
    except Exception:
        release_report_generation_lease(session_id, candidate_id, lease_token)
        raise
    finally:
        db.close()

    if not readiness["ready"]:
        try:
            if _report_is_ready(existing_context_report):
                release_report_generation_lease(session_id, candidate_id, lease_token)
                return {"status": "generated", "message": "The existing scored report was kept because the refresh did not have enough evidence."}
            report = _grounded_fallback_report(context, transcript)
            report["verdict"] = "Evidence Limited"
            report["report_status"] = "insufficient_evidence"
            report["evidence_summary"] = readiness
            report["summary"] = (
                "The interview ended before enough grounded answer or coding evidence was captured for reliable scoring. "
                f"{readiness['reason']} Resume guidance remains available separately."
            )
            if not save_report_if_lease_owner(
                session_id=session_id, candidate_id=candidate_id, token=lease_token, report=report
            ):
                return {"status": "in_progress", "message": "A newer report generation owns this session."}
            log_event(
                session_id=session_id,
                event_type="post_interview_report_insufficient",
                actor="system",
                payload={"evidence": readiness},
            )
            return {"status": "not_enough_signal", "message": report["summary"], "evidence": readiness}
        except Exception as exc:
            release_report_generation_lease(session_id, candidate_id, lease_token)
            logger.warning("[PostReport] Could not persist insufficient-evidence report for session %s: %s", session_id, exc)
            return {"status": "error", "message": str(exc)}

    try:
        if not renew_report_generation_lease(session_id, candidate_id, lease_token):
            return {"status": "in_progress", "message": "A newer report generation owns this session."}
        context_sections = _session_context_sections(context)
        report = evaluation_service.evaluate_interview(
            history=transcript,
            job_details=job_details,
            candidate_details=candidate_details,
            evaluation_notes=context_sections.get("evaluation_notes") or [],
            context_sections=context_sections,
        )
        if report.get("verdict") in {"Error", "Evidence Limited"}:
            if _report_is_ready(existing_context_report):
                release_report_generation_lease(session_id, candidate_id, lease_token)
                return {"status": "generated", "message": "The existing scored report was kept because the evaluator refresh failed validation."}
            report = _grounded_fallback_report(context, transcript)
            report["report_status"] = "generation_failed"
        else:
            report["report_status"] = "ready"
        report["evidence_summary"] = readiness
        report = _normalize_report_for_display(report, context)
        report["evidence_profile"] = evidence_profile(context_sections.get("evaluation_notes") or [])
        report["progress"] = compare_progress(report["evidence_profile"], get_recent_completed_reports(candidate_id, exclude_session_id=session_id))
        if report.get("delivery_coaching"):
            report["delivery_coaching"] = add_delivery_coaching(report["delivery_coaching"], transcript)
        if not renew_report_generation_lease(session_id, candidate_id, lease_token):
            return {"status": "in_progress", "message": "A newer report generation owns this session."}
        if not save_report_if_lease_owner(
            session_id=session_id, candidate_id=candidate_id, token=lease_token, report=report
        ):
            return {"status": "in_progress", "message": "A newer report generation owns this session."}
        if report.get("report_status") == "ready":
            update_candidate_memory(candidate_id, report, increment_interview_count=not had_existing_report)
        if not had_existing_report and report.get("report_status") == "ready":
            append_behavior_raw(
                candidate_id=candidate_id,
                session_id=session_id,
                interview_type=session.get("interview_type"),
                observation_type="post_interview_report",
                raw_text=report.get("summary", "Post-interview report generated."),
                structured={
                    "verdict": report.get("verdict"),
                    "technical_score": report.get("technical_score"),
                    "behavioral_score": report.get("behavioral_score"),
                    "confidence_score": report.get("confidence_score"),
                    "strengths": report.get("strengths"),
                    "weaknesses": report.get("weaknesses"),
                },
            )
        log_event(
            session_id=session_id,
            event_type="post_interview_report_generated",
            actor="system",
            payload={"verdict": report.get("verdict")},
        )
        if report.get("report_status") != "ready":
            return {"status": "generation_failed", "message": report.get("summary", "The evaluator could not produce a valid scored report.")}
        return {"status": "generated", "message": "Post-interview report generated."}
    except Exception as exc:
        release_report_generation_lease(session_id, candidate_id, lease_token)
        logger.warning("[PostReport] Could not generate report for session %s: %s", session_id, exc)
        return {"status": "error", "message": str(exc)}
