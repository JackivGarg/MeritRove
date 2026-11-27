"""
voice_handler.py — WebSocket session handler for live voice interviews.

This module handles:
  - VAD (Voice Activity Detection) via energy thresholding
  - Whisper STT (speech-to-text)
  - LangGraph interview graph invocation (replaces old voice_service)
  - edge-tts TTS (text-to-speech)
  - WebSocket keepalive heartbeat
  - Per-turn error recovery

The LangGraph graph is invoked once per turn with the user's transcribed
answer. It returns the AI's response text, routing decision, and score.
"""

import asyncio
import base64
import json
import numpy as np
import io
import wave
import time
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import WebSocket, WebSocketDisconnect
from faster_whisper import WhisperModel
import edge_tts
from backend.graph.graph import invoke_interview_graph, seed_interview_graph
from backend.graph.adaptive_interviewer import plan_dsa_handoff
from backend.services.interview_transport import SessionTransport, LiveResponse, TurnSuperseded, send_epoch, prepare_opening_audio
from backend.services.long_answer_review import review_long_answer
from backend.services.interview_context_v2 import build_interview_brief, enabled
from backend.services.interview_time_budget import TimeBudget, CLOSING_TEXT
from backend.services.interview_speech import FluxRecognitionSession
from backend.services.dsa_session_service import dsa_session_service
from backend.services.dsa_flow_utils import dsa_code_revision
from backend.services.behavior_insight_service import (
    append_behavior_raw,
    observe_interview_buffer_async_payload,
    observe_turn_async_payload,
)
from backend.services.local_dsa_helper_service import local_dsa_helper_service
from backend.services.cache_service import cache_service
from backend.services.interview_persistence_service import (
    get_latest_live_state_snapshot,
    log_event as persist_event,
    mark_session_started,
    save_live_state_snapshot,
    append_owned_runtime_event,
    is_runtime_owner,
    update_round_progress,
)
from backend.services.company_interview_context import (
    build_round_summary,
    dsa_continuation,
    merge_round_summary,
    next_topic_index,
    ordered_topics,
    topic_requires_dsa,
)
import os

logger = logging.getLogger("interviewer.voice")

# Load Whisper model globally to avoid reloading.
# Defaults stay free/local, while env vars let us trade accuracy vs latency.
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base.en")
WHISPER_DEVICE = os.environ.get("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE_TYPE", "int8")
whisper_model = WhisperModel(
    WHISPER_MODEL,
    device=WHISPER_DEVICE,
    compute_type=WHISPER_COMPUTE_TYPE,
)
logger.info(
    f"[Voice] Whisper model loaded: {WHISPER_MODEL} "
    f"({WHISPER_DEVICE}, {WHISPER_COMPUTE_TYPE})"
)

# Energy threshold for VAD
# Int16 range is 0-32767. Fan noise is typically 200-800 RMS.
# Human speech is typically 2000-10000+ RMS.
ENERGY_THRESHOLD = int(os.environ.get("VOICE_ENERGY_THRESHOLD", "2000"))

# Number of silent frames to wait before treating utterance as complete
# At 4096 samples/chunk @ 16kHz: each chunk is ~256ms
# 12 chunks is roughly 3 seconds. This avoids cutting off candidates who
# pause briefly while thinking through a longer answer.
SILENCE_THRESHOLD = max(3, int(os.environ.get("VOICE_SILENCE_FRAMES", "5")))

# How often (seconds) to send a keepalive ping to prevent uvicorn from
# closing the WebSocket during long Whisper/Gemini API calls
KEEPALIVE_INTERVAL = 8


async def _send(websocket: WebSocket, data: dict, lock: Optional[asyncio.Lock] = None):
    """Send a JSON dict as text over websocket, using a lock to prevent concurrent write errors."""
    if lock:
        async with lock:
            await websocket.send_text(json.dumps(data))
    else:
        await websocket.send_text(json.dumps(data))


async def _send_streamed_text(
    websocket: WebSocket,
    *,
    role: str,
    text: str,
    lock: Optional[asyncio.Lock] = None,
    delay_seconds: float = 0,
):
    """Render AI text progressively in the UI before TTS playback starts."""
    stream_id = f"{role}_{int(time.time() * 1000)}"
    await _send(websocket, {"type": "text_stream_start", "role": role, "stream_id": stream_id}, lock)
    words = text.split(" ")
    for index, word in enumerate(words):
        suffix = " " if index < len(words) - 1 else ""
        await _send(
            websocket,
            {"type": "text_delta", "role": role, "stream_id": stream_id, "text": f"{word}{suffix}"},
            lock,
        )
        if delay_seconds:
            await asyncio.sleep(delay_seconds)
    await _send(websocket, {"type": "text_stream_end", "role": role, "stream_id": stream_id}, lock)


async def _keepalive_loop(websocket: WebSocket, stop_event: asyncio.Event, lock: asyncio.Lock):
    """
    Runs concurrently with the main session loop.
    Sends a 'ping' message every KEEPALIVE_INTERVAL seconds to prevent
    the WebSocket from being considered idle and closed.
    Uses the provided lock to avoid concurrent write issues with the main loop.
    """
    while not stop_event.is_set():
        try:
            await asyncio.sleep(KEEPALIVE_INTERVAL)
        except asyncio.CancelledError:
            break

        if stop_event.is_set():
            break

        try:
            async with lock:
                await websocket.send_text(json.dumps({"type": "ping"}))
            logger.debug("[Voice] Keepalive ping sent.")
        except Exception:
            logger.warning("[Voice] Keepalive: WebSocket already closed, stopping heartbeat.")
            break


class VoiceConnectionManager:

    async def handle_session(
        self,
        websocket: WebSocket,
        job_details: dict,
        candidate_details: dict,
        resume_profile: dict,
        question_file: dict,
        mode_config: Optional[dict] = None,
        interview_session_id: Optional[int] = None,
        resume_review: Optional[dict] = None,
        candidate_memory: Optional[dict] = None,
        opening_audio: Optional[str] = None,
        closing_audio: Optional[str] = None,
        runtime_owner: Optional[dict] = None,
    ):
        await websocket.accept()
        mode_config = mode_config or question_file.get("mode_config") or {}
        candidate_memory = candidate_memory or {}
        candidate_name = candidate_details.get('name', 'Candidate')
        job_title = job_details.get('title', 'the position')
        interview_type = mode_config.get("interview_type") or question_file.get("interview_type") or question_file.get("mode", "normal")
        if enabled("INTERVIEW_V2_CONTEXT_ENABLED", True) and not question_file.get("interview_brief"):
            question_file = {**question_file, "interview_brief": build_interview_brief(resume_profile, question_file, job_details, candidate_memory)}
        runtime_owner = runtime_owner or {}
        state_revision = 0
        budget = TimeBudget()
        deadline_task = None
        closing_audio_task = None
        recognizer = None
        recognition_buffer = bytearray()
        silence_elapsed_ms = 0.0
        longest_pause_ms = 0.0
        last_voiced_at = None
        latency_origins = {}
        logger.info(f"[Voice] ═══════════════════════════════════════════════")
        logger.info(f"[Voice] Session started | candidate={candidate_name} | job={job_title}")
        logger.info(f"[Voice]   Interview type={interview_type} | mode={mode_config.get('display_name')}")
        logger.info(f"[Voice]   VAD threshold={ENERGY_THRESHOLD} | silence_frames={SILENCE_THRESHOLD} | keepalive={KEEPALIVE_INTERVAL}s")
        logger.info(f"[Voice]   Topics: {len(question_file.get('topics', []))} | Resume skills: {len(resume_profile.get('skills', []))}")
        logger.info(f"[Voice] ═══════════════════════════════════════════════")

        # ── Session State ─────────────────────────────────────────
        audio_buffer = bytearray()
        is_speaking = False
        silence_frames = 0
        ambient_energy = 0.0
        utterance_voiced_bytes = 0
        utterance_pause_count = 0
        utterance_longest_pause_frames = 0
        utterance_number = 0
        partial_review_task: Optional[asyncio.Task] = None
        partial_review_utterance = 0
        last_partial_review_seconds = 0.0
        redirect_instruction = ""
        AMBIENT_ALPHA = 0.98  # Rolling average smoothing factor

        # Gate: ignore all incoming mic audio while AI is playing
        ai_is_speaking = False
        ai_speak_start_time = 0.0
        ai_speak_expected_duration = 0.0

        # LangGraph thread ID — MUST be unique per session to avoid state leaks
        # Using timestamp ensures each new interview session starts with a clean state
        session_ts = int(time.time() * 1000)
        thread_id = f"interview_{job_details.get('job_id', 0)}_{candidate_details.get('candidate_id', 0)}_{session_ts}"
        session_started_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
        # Human-readable in Langfuse Sessions while still uniquely tied to the
        # durable database session when one is available.
        langfuse_session_id = f"interview-{interview_session_id or thread_id}-{session_started_at}"
        graph_config = {"configurable": {"thread_id": thread_id}}
        logger.info(f"[Voice] LangGraph thread_id={thread_id}")

        def graph_trace_metadata(phase: str) -> dict:
            return {
                "phase": phase,
                "thread_id": thread_id,
                "candidate_id": candidate_details.get("candidate_id"),
                "interview_session_id": interview_session_id,
                "langfuse_session_id": langfuse_session_id,
                "langfuse_session_started_at": session_started_at,
                "job_id": job_details.get("job_id"),
                "interview_type": interview_type,
                "company": job_details.get("company") or question_file.get("company"),
                "role_key": job_details.get("role_key") or question_file.get("role_key"),
                "mode_display_name": mode_config.get("display_name"),
            }

        # Lock for synchronizing WebSocket sends between main loop and keepalive heartbeat
        ws_lock = asyncio.Lock()
        planner_graph_lock = asyncio.Lock()

        # Stop event for the keepalive task
        stop_keepalive = asyncio.Event()
        session_closing = asyncio.Event()

        keepalive_task: Optional[asyncio.Task] = None

        # Track the final graph state for evaluation
        final_graph_state = None
        accepted_graph_state = None
        pending_answer_prefix = ""
        pending_retry_base_state = None
        active_spoken_answer_text = ""
        active_spoken_retry_base_state = None
        retry_thread_counter = 0
        post_dsa_transition: Optional[dict] = None
        verbal_elapsed_base = 0.0
        verbal_clock_started = time.monotonic()
        delivery_observations: list[dict] = []
        interview_preferences = {
            "delivery_coaching": websocket.query_params.get("delivery_coaching") == "true",
            "confidence_before": None,
        }
        try:
            rating = int(websocket.query_params.get("confidence_before", ""))
            if 1 <= rating <= 5:
                interview_preferences["confidence_before"] = rating
        except (TypeError, ValueError):
            pass
        dsa_mode_active = False
        dsa_phase = "idle"
        interview_phase = "normal"
        dsa_switch_sent_topics = set()
        dsa_helper_context: dict = {}
        dsa_prep_started_at: Optional[float] = None
        dsa_prep_exchange_count = 0
        dsa_prep_auto_open_task: Optional[asyncio.Task] = None
        dsa_post_submit_followup = ""
        dsa_post_submit_review: dict = {}
        hybrid_resume_pending = False
        hybrid_resume_topic_index: Optional[int] = None
        latest_code_snapshot = {"code": "", "explanation": "", "language": "python", "revision": ""}
        last_planner_spoke_at = 0.0
        last_dsa_unprompted_review_at = 0.0
        last_dsa_observer_started_at = 0.0
        last_dsa_observer_revision = ""
        insight_buffer: list[dict] = []
        live_transcript_window: list[dict] = []
        insight_buffer_lock = asyncio.Lock()
        insight_flush_tasks: set[asyncio.Task] = set()
        dsa_observer_tasks: set[asyncio.Task] = set()
        persistence_tasks: set[asyncio.Task] = set()
        checkpoint_tail: Optional[asyncio.Task] = None
        planner_turn_busy = False
        resume_seed_pending = False
        event_write_queue: asyncio.Queue[dict] = asyncio.Queue()

        async def event_writer_loop() -> None:
            while True:
                event = await event_write_queue.get()
                try:
                    if runtime_owner:
                        await asyncio.to_thread(append_owned_runtime_event, event["session_id"], runtime_owner["connection_id"],
                            event["event_type"], event["actor"], event.get("payload") or {})
                    else:
                        await asyncio.to_thread(persist_event, **event)
                except Exception as exc:
                    logger.warning("[Voice] Event persistence failed for %s: %s", event.get("event_type"), exc)
                finally:
                    event_write_queue.task_done()

        event_writer_task: Optional[asyncio.Task] = None

        def log_event(**event) -> None:
            """Queue ordered audit writes without blocking audio or planner handling."""
            event_write_queue.put_nowait(event)

        recoverable_state_keys = {
            "messages",
            "evaluation_notes",
            "round_summaries",
            "current_topic_index",
            "current_topic_turn",
            "current_topic_score",
            "grader_reasoning",
            "route",
            "is_complete",
            "next_action",
            "dsa_phase",
            "interview_phase",
            "dsa_helper_context",
            "topic_coverage",
            "conversation_summary",
            "verbal_elapsed_seconds",
            "interview_preferences",
            "delivery_observations",
            "round_started_message_index",
            "interview_brief", "conversation_ledger", "time_budget", "state_revision", "connection_id",
        }

        def recoverable_graph_state(state: Optional[dict]) -> dict:
            return {key: (state or {}).get(key) for key in recoverable_state_keys if key in (state or {})}

        restored_snapshot = None
        if interview_session_id:
            live_key = cache_service.key(
                "candidate",
                candidate_details.get("candidate_id"),
                "session",
                interview_session_id,
                "live-state",
            )
            cached_live = cache_service.get_json(live_key)
            persisted_live = await asyncio.to_thread(get_latest_live_state_snapshot, interview_session_id)
            candidates = [
                item for item in [cached_live, persisted_live]
                if isinstance(item, dict) and item.get("graph_state")
            ]
            restored_snapshot = max(candidates, key=lambda item: (int(item.get("connection_epoch") or 0),
                int(item.get("revision") or 0), float(item.get("updated_at") or 0)), default=None)

        restored_graph_state = (restored_snapshot or {}).get("graph_state") or {}
        budget = TimeBudget.restore(restored_graph_state.get("time_budget"))
        if not restored_graph_state.get("time_budget"):
            budget.verbal_seconds = float(restored_graph_state.get("verbal_elapsed_seconds") or 0)
        if restored_graph_state and not restored_graph_state.get("is_complete"):
            final_graph_state = dict(restored_graph_state)
            accepted_graph_state = dict(restored_graph_state)
            verbal_elapsed_base = float(restored_graph_state.get("verbal_elapsed_seconds") or 0)
            delivery_observations = list(restored_graph_state.get("delivery_observations") or [])
            interview_preferences = restored_graph_state.get("interview_preferences") or interview_preferences
            pending_answer_prefix = str(restored_snapshot.get("pending_answer_prefix") or "")
            pending_retry_base_state = restored_snapshot.get("pending_retry_base_state")
            dsa_helper_context = dict(restored_graph_state.get("dsa_helper_context") or {})
            dsa_phase = str(restored_graph_state.get("dsa_phase") or "idle")
            interview_phase = str(restored_graph_state.get("interview_phase") or ("dsa" if dsa_phase in {"pre_coding", "coding", "post_submit"} else "normal"))
            live_transcript_window = list((restored_snapshot or {}).get("recent_transcript") or [])[-8:]
            latest_code_snapshot = dict((restored_snapshot or {}).get("latest_code_snapshot") or latest_code_snapshot)
            resume_seed_pending = True
            logger.info(
                "[Voice] Restored live state for session %s at round %s",
                interview_session_id,
                restored_graph_state.get("current_topic_index"),
            )

        def schedule_live_state_update(reason: str) -> None:
            """Persist disposable working memory without blocking the voice loop."""
            candidate_id = candidate_details.get("candidate_id")
            if not interview_session_id or not candidate_id:
                return
            graph_state = final_graph_state or accepted_graph_state or {}
            snapshot = {
                "reason": reason,
                "interview_type": interview_type,
                "interview_phase": interview_phase,
                "dsa_phase": dsa_phase,
                "current_topic_index": graph_state.get("current_topic_index"),
                "current_topic_turn": graph_state.get("current_topic_turn"),
                "round_summaries": graph_state.get("round_summaries") or [],
                "graph_state": recoverable_graph_state(graph_state),
                "current_question": dsa_helper_context.get("question") or question_file.get("prepared_dsa", {}).get("question", {}),
                "recent_transcript": list(live_transcript_window[-8:]),
                "latest_code_snapshot": dict(latest_code_snapshot),
                "pending_answer_prefix": pending_answer_prefix,
                "pending_retry_base_state": recoverable_graph_state(pending_retry_base_state) if pending_retry_base_state else None,
                "latest_code_observation": dsa_helper_context.get("latest_code_observation") or {},
                "planner": {
                    "last_planner_spoke_at": last_planner_spoke_at,
                    "last_dsa_unprompted_review_at": last_dsa_unprompted_review_at,
                },
                "insight_buffer": list(insight_buffer[-12:]),
                "updated_at": time.time(),
            }
            key = cache_service.key("candidate", candidate_id, "session", interview_session_id, "live-state")
            snapshot.update(runtime_owner, revision=state_revision)
            async def ordered_cache(previous):
                if previous: await asyncio.gather(previous, return_exceptions=True)
                if runtime_owner and not await asyncio.to_thread(is_runtime_owner, interview_session_id, runtime_owner["connection_id"]): return
                await asyncio.to_thread(cache_service.set_json, key, snapshot, 40 * 60)
            nonlocal checkpoint_tail
            task = asyncio.create_task(ordered_cache(checkpoint_tail))
            checkpoint_tail = task
            persistence_tasks.add(task)
            task.add_done_callback(persistence_tasks.discard)

        def schedule_runtime_checkpoint(reason: str, completed_summary: Optional[dict] = None) -> None:
            nonlocal checkpoint_tail, state_revision
            if not interview_session_id:
                return
            graph_state = final_graph_state or accepted_graph_state or {}
            state_revision += 1
            graph_state.update(time_budget=budget.snapshot(), state_revision=state_revision,
                connection_id=runtime_owner.get("connection_id"))
            snapshot = {
                "reason": reason,
                "interview_type": interview_type,
                "interview_phase": interview_phase,
                "dsa_phase": dsa_phase,
                "graph_state": recoverable_graph_state(graph_state),
                "recent_transcript": list(live_transcript_window[-8:]),
                "latest_code_snapshot": dict(latest_code_snapshot),
                "pending_answer_prefix": pending_answer_prefix,
                "pending_retry_base_state": recoverable_graph_state(pending_retry_base_state) if pending_retry_base_state else None,
                "updated_at": time.time(),
                **runtime_owner, "revision": state_revision,
            }
            active_index = int(graph_state.get("current_topic_index", 0) or 0)

            def persist_checkpoint() -> None:
                if runtime_owner:
                    if not append_owned_runtime_event(interview_session_id, runtime_owner["connection_id"], "live_state_snapshot", "system", snapshot): return
                else:
                    save_live_state_snapshot(interview_session_id, snapshot)
                update_round_progress(
                    interview_session_id,
                    active_round_index=active_index if interview_phase != "complete" else None,
                    completed_summary=completed_summary,
                    connection_id=runtime_owner.get("connection_id"),
                )

            async def ordered_checkpoint(previous):
                if previous:
                    await asyncio.gather(previous, return_exceptions=True)
                await asyncio.to_thread(persist_checkpoint)
            task = asyncio.create_task(ordered_checkpoint(checkpoint_tail))
            checkpoint_tail = task
            persistence_tasks.add(task)
            task.add_done_callback(lambda done: persistence_tasks.discard(done))
            schedule_live_state_update(reason)

        def stage_next_round_after_dsa() -> tuple[Optional[int], dict]:
            nonlocal final_graph_state, accepted_graph_state, verbal_clock_started
            verbal_clock_started = time.monotonic()
            budget.switch("verbal")
            state = dict(final_graph_state or accepted_graph_state or {})
            current_index = int(state.get("current_topic_index", 0) or 0)
            summary = build_round_summary(
                question_file,
                current_index,
                state.get("evaluation_notes") or [],
                dsa_context=dsa_helper_context,
            )
            state["round_summaries"] = merge_round_summary(state.get("round_summaries") or [], summary)
            candidate_next_index = (int(post_dsa_transition.get("current_topic_index") or 0)
                if post_dsa_transition and not post_dsa_transition.get("is_complete") else next_topic_index(question_file, current_index))
            state["dsa_phase"] = "complete"
            state["interview_phase"] = "normal" if candidate_next_index is not None else "complete"
            if candidate_next_index is not None:
                state["current_topic_index"] = candidate_next_index
                state["current_topic_turn"] = 1
                state["current_topic_score"] = 0
                state["grader_reasoning"] = ""
                state["route"] = ""
            final_graph_state = state
            accepted_graph_state = state
            schedule_runtime_checkpoint("dsa_round_completed", summary)
            return candidate_next_index, summary

        async def decide_dsa_continuation(current_index: int) -> tuple[str, Optional[int]]:
            nonlocal post_dsa_transition
            if interview_type not in {"hybrid", "company"}:
                return dsa_continuation(interview_type, question_file, current_index)
            state = {**(final_graph_state or accepted_graph_state or {}), "question_file": question_file,
                "resume_profile": resume_profile, "candidate_memory": candidate_memory,
                "mode_config": mode_config, "dsa_helper_context": dsa_helper_context}
            post_dsa_transition = await asyncio.to_thread(plan_dsa_handoff, state)
            if post_dsa_transition.get("is_complete"):
                return "end_interview", None
            return "continue_normal", int(post_dsa_transition.get("current_topic_index") or 0)

        async def close_dsa_speech():
            nonlocal final_graph_state, accepted_graph_state
            if post_dsa_transition and post_dsa_transition.get("is_complete"):
                final_graph_state = {**post_dsa_transition, "dsa_phase": "complete", "interview_phase": "complete"}
                accepted_graph_state = final_graph_state
                schedule_runtime_checkpoint("dsa_interview_completed")
                text = post_dsa_transition.get("planner_response") or "Thank you for your time."
                await _send_streamed_text(websocket, role="ai", text=text, lock=ws_lock)
                await self._speak_and_send(websocket, text, ws_lock)
                if interview_session_id:
                    log_event(session_id=interview_session_id, event_type="ai_text", actor="ai", payload={"text": text})
            await websocket.wait_playback()

        def branch_graph_thread_for_retry() -> None:
            nonlocal thread_id, graph_config, retry_thread_counter
            retry_thread_counter += 1
            thread_id = (
                f"interview_{job_details.get('job_id', 0)}_"
                f"{candidate_details.get('candidate_id', 0)}_{session_ts}_retry_{retry_thread_counter}"
            )
            graph_config = {"configurable": {"thread_id": thread_id}}
            logger.info("[Voice] Branched LangGraph thread for interrupted answer retry: %s", thread_id)

        def build_retry_state(base_state: Optional[dict], answer_text: str) -> dict:
            state = dict(base_state or {})
            state.setdefault("resume_profile", resume_profile)
            state.setdefault("question_file", question_file)
            state.setdefault("job_details", job_details)
            state.setdefault("candidate_name", candidate_name)
            state.setdefault("current_topic_index", 0)
            state.setdefault("current_topic_turn", 0)
            state.setdefault("current_topic_score", 0)
            state.setdefault("grader_reasoning", "")
            state.setdefault("planner_instruction", "")
            state.setdefault("is_complete", False)
            state.setdefault("next_action", "")
            state.setdefault("evaluation_notes", [])
            state.setdefault("round_summaries", [])
            state.setdefault("route", "")
            state["messages"] = list((base_state or {}).get("messages") or [])
            state["messages"].append({"role": "user", "content": answer_text})
            state["mode_config"] = mode_config
            state["candidate_memory"] = candidate_memory
            state["resume_review"] = resume_review or {}
            state["dsa_phase"] = dsa_phase
            state["interview_phase"] = interview_phase
            state["dsa_helper_context"] = dsa_helper_context
            state["dsa_prep_exchange_count"] = dsa_prep_exchange_count
            state["last_planner_spoke_at"] = last_planner_spoke_at
            if dsa_phase in {"pre_coding", "coding", "post_submit"}:
                state["force_planner_only"] = True
                state["route"] = "dsa_live"
                state["planner_event"] = {
                    "type": "candidate_turn",
                    "candidate_text": answer_text,
                    "code_revision": latest_code_snapshot.get("revision", ""),
                }
                state["planner_instruction"] = (
                    "Treat the candidate's amended speech as the same DSA turn. Decide whether to remain silent, respond directly, "
                    "or call the private DSA tool. Do not grade, generate a new topic, or end the interview."
                )
            return state

        async def append_interview_memory_event(role: str, text: str, metadata: Optional[dict] = None) -> None:
            if not text.strip():
                return
            live_transcript_window.append({"role": role, "text": text.strip(), "ts": time.time()})
            del live_transcript_window[:-8]
            async with insight_buffer_lock:
                insight_buffer.append(
                    {
                        "role": role,
                        "text": text.strip(),
                        "metadata": metadata or {},
                        "ts": time.time(),
                    }
                )
            schedule_live_state_update("transcript_event")

        async def announce_next_round(next_index: int) -> None:
            nonlocal final_graph_state, accepted_graph_state
            nonlocal post_dsa_transition
            nonlocal ai_is_speaking, ai_speak_start_time, ai_speak_expected_duration
            topics = ordered_topics(question_file)
            if next_index < 0 or next_index >= len(topics):
                return
            next_topic = topics[next_index]
            next_name = next_topic.get("topic") or next_topic.get("round_name") or "the next round"
            next_question = next_topic.get("primary_question") or "Tell me about a relevant example from your experience."
            transition_input = {
                "messages": [],
                "current_topic_index": next_index,
                "current_topic_turn": 1,
                "current_topic_score": 0,
                "grader_reasoning": "",
                "round_summaries": (final_graph_state or {}).get("round_summaries") or [],
                "dsa_phase": "complete",
                "interview_phase": "normal",
                "dsa_helper_context": {},
                "force_planner_only": True,
                "planner_event": {},
                "route": "next_topic",
                "planner_instruction": (
                    f"The previous coding round is complete. Transition clearly to the next configured round, '{next_name}'. "
                    f"Briefly acknowledge the transition, then ask exactly this primary question: \"{next_question}\". "
                    f"Use this private interviewer behavior: {next_topic.get('interviewer_prompt') or ''}"
                ),
            }
            if post_dsa_transition:
                result = post_dsa_transition
                post_dsa_transition = None
                branch_graph_thread_for_retry()
                await asyncio.to_thread(seed_interview_graph, result, graph_config)
            else:
                result = await asyncio.wait_for(
                asyncio.to_thread(
                    invoke_interview_graph,
                    transition_input,
                    graph_config,
                    trace_metadata=graph_trace_metadata("ordered_round_transition_after_dsa"),
                ),
                timeout=45.0,
                )
            final_graph_state = result
            accepted_graph_state = result
            response = str(result.get("planner_response") or result.get("messages", [{}])[-1].get("content") or "")
            if not response:
                response = f"That completes the coding round. Let's move to {next_name}. {next_question}"
            await _send(
                websocket,
                {"type": "round_transition", "current_round_index": next_index, "current_round": next_topic},
                ws_lock,
            )
            await _send_streamed_text(websocket, role="ai", text=response, lock=ws_lock)
            await append_interview_memory_event("ai", response, {"phase": "round_transition", "round_index": next_index})
            if interview_session_id:
                log_event(
                    session_id=interview_session_id,
                    event_type="ai_text",
                    actor="ai",
                    payload={"text": response, "phase": "round_transition", "round_index": next_index},
                )
            schedule_runtime_checkpoint("ordered_round_transition")
            ai_is_speaking = True
            ai_speak_start_time = time.time()
            ai_speak_expected_duration = len(response) / 10.0 + 5.0
            await self._speak_and_send(websocket, response, ws_lock)

        async def flush_insight_buffer(reason: str, *, wait: bool = False) -> None:
            candidate_id = candidate_details.get("candidate_id")
            insight_prompt = mode_config.get("insight_agent_prompt")
            if not interview_session_id or not candidate_id or not insight_prompt:
                return
            async with insight_buffer_lock:
                if len(insight_buffer) < 2:
                    return
                snapshot = list(insight_buffer)
                insight_buffer.clear()

            def run_observer() -> bool:
                return observe_interview_buffer_async_payload(
                    candidate_id=candidate_id,
                    session_id=interview_session_id,
                    interview_type=interview_type,
                    insight_agent_prompt=insight_prompt,
                    buffered_messages=snapshot,
                    metadata={
                        "reason": reason,
                        "job_title": job_title,
                        "question_topics": [
                            topic.get("topic") or topic.get("round_name")
                            for topic in question_file.get("topics", [])
                        ],
                    },
                )

            async def process_snapshot() -> bool:
                succeeded = await asyncio.to_thread(run_observer)
                if not succeeded:
                    # Keep failed evidence ahead of newer turns so the next flush retries it.
                    async with insight_buffer_lock:
                        insight_buffer[:0] = snapshot
                return succeeded

            task = asyncio.create_task(process_snapshot())
            insight_flush_tasks.add(task)
            task.add_done_callback(lambda done: insight_flush_tasks.discard(done))
            if wait:
                await task

        async def insight_buffer_loop() -> None:
            while True:
                await asyncio.sleep(60)
                await flush_insight_buffer("periodic_60s")

        insight_buffer_task: Optional[asyncio.Task] = None

        def schedule_turn_observation(candidate_text: str, ai_text: str, metadata: Optional[dict] = None) -> None:
            if not interview_session_id:
                return
            candidate_id = candidate_details.get("candidate_id")
            if not candidate_id:
                return
            insight_prompt = mode_config.get("insight_agent_prompt")
            if not insight_prompt:
                return
            task = asyncio.create_task(
                asyncio.to_thread(
                    observe_turn_async_payload,
                    candidate_id=candidate_id,
                    session_id=interview_session_id,
                    interview_type=interview_type,
                    insight_agent_prompt=insight_prompt,
                    candidate_text=candidate_text,
                    ai_text=ai_text,
                    metadata=metadata or {},
                )
            )
            persistence_tasks.add(task)
            task.add_done_callback(lambda done: persistence_tasks.discard(done))

        def append_raw_observation(observation_type: str, raw_text: str, structured: Optional[dict] = None) -> None:
            if not interview_session_id:
                return
            candidate_id = candidate_details.get("candidate_id")
            if not candidate_id:
                return
            task = asyncio.create_task(
                asyncio.to_thread(
                    append_behavior_raw,
                    candidate_id=candidate_id,
                    session_id=interview_session_id,
                    interview_type=interview_type,
                    observation_type=observation_type,
                    raw_text=raw_text,
                    structured=structured or {},
                )
            )
            persistence_tasks.add(task)
            task.add_done_callback(lambda done: persistence_tasks.discard(done))

        async def invoke_dsa_planner_event(event: dict, *, trace_phase: str) -> bool:
            """Send a private DSA trigger through the planner; only planner-approved text may speak."""
            nonlocal final_graph_state, accepted_graph_state, dsa_helper_context
            nonlocal ai_is_speaking, ai_speak_start_time, ai_speak_expected_duration, last_planner_spoke_at
            nonlocal planner_turn_busy

            if session_closing.is_set():
                return False
            event_revision = str(event.get("code_revision") or "")
            if event_revision and event_revision != str(latest_code_snapshot.get("revision") or ""):
                logger.info("[Voice] Suppressed stale DSA planner event revision=%s", event_revision)
                return False
            if ai_is_speaking or planner_turn_busy:
                logger.info("[Voice] Suppressed DSA planner event while interviewer is already speaking.")
                return False
            planner_turn_busy = True

            event_context = {
                **dsa_helper_context,
                "current_code": latest_code_snapshot.get("code", ""),
                "current_explanation": latest_code_snapshot.get("explanation", ""),
                "current_language": latest_code_snapshot.get("language", "python"),
                "code_revision": latest_code_snapshot.get("revision", ""),
            }
            instruction = str(event.get("instruction") or "").strip() or (
                "Privately evaluate this DSA event. Speak only if the supplied evidence is current, useful, and warrants interrupting the candidate. "
                "Otherwise remain silent. Never ask the candidate to show or paste code."
            )
            graph_input = {
                "messages": [],
                "resume_profile": resume_profile,
                "question_file": question_file,
                "mode_config": mode_config,
                "candidate_memory": candidate_memory,
                "dsa_phase": dsa_phase,
                "interview_phase": interview_phase,
                "dsa_helper_context": event_context,
                "dsa_prep_exchange_count": dsa_prep_exchange_count,
                "last_planner_spoke_at": last_planner_spoke_at,
                "job_details": job_details,
                "resume_review": resume_review or {},
                "candidate_name": candidate_name,
                "force_planner_only": True,
                "planner_event": event,
                "planner_instruction": instruction,
                "route": "dsa_live",
            }
            try:
                async with planner_graph_lock:
                    if event_revision and event_revision != str(latest_code_snapshot.get("revision") or ""):
                        return False
                    graph_result = await asyncio.wait_for(
                        asyncio.to_thread(
                            invoke_interview_graph,
                            graph_input,
                            graph_config,
                            trace_metadata=graph_trace_metadata(trace_phase),
                        ),
                        timeout=45.0,
                    )
            except asyncio.TimeoutError:
                logger.warning("[Voice] DSA planner event timed out: %s", event.get("type"))
                planner_turn_busy = False
                return False
            except Exception as exc:
                logger.warning("[Voice] DSA planner event failed: %s", exc)
                planner_turn_busy = False
                return False

            final_graph_state = graph_result
            accepted_graph_state = graph_result
            dsa_helper_context = graph_result.get("dsa_helper_context") or event_context
            action = str(graph_result.get("planner_action") or "silent")
            response = str(graph_result.get("planner_response") or "").strip()
            if interview_session_id:
                log_event(
                    session_id=interview_session_id,
                    event_type="dsa_planner_decision",
                    actor="system",
                    payload={
                        "trigger": event.get("type"),
                        "action": action,
                        "code_revision": event_revision,
                        "decision": graph_result.get("planner_decision") or {},
                    },
                )
            if action != "speak" or not response:
                planner_turn_busy = False
                return False
            if event_revision and event_revision != str(latest_code_snapshot.get("revision") or ""):
                logger.info("[Voice] Suppressed planner response after code changed.")
                planner_turn_busy = False
                return False
            if ai_is_speaking:
                logger.info("[Voice] Suppressed overlapping DSA planner response.")
                planner_turn_busy = False
                return False

            try:
                await _send_streamed_text(websocket, role="ai", text=response, lock=ws_lock)
                last_planner_spoke_at = time.time()
                ai_is_speaking = True
                ai_speak_start_time = time.time()
                ai_speak_expected_duration = len(response) / 10.0 + 4.0
                await append_interview_memory_event(
                    "ai",
                    response,
                    {"kind": "dsa_planner_event", "trigger": event.get("type"), "code_revision": event_revision},
                )
                if interview_session_id:
                    log_event(
                        session_id=interview_session_id,
                        event_type="ai_text",
                        actor="ai",
                        payload={"text": response, "trigger": event.get("type"), "code_revision": event_revision},
                    )
                success = await self._speak_and_send(websocket, response, ws_lock)
                if not success:
                    ai_is_speaking = False
                return success
            finally:
                planner_turn_busy = False

        async def run_dsa_snapshot_observer(
            *,
            code_text: str,
            explanation_text: str,
            language: str,
            code_revision: str,
        ) -> None:
            nonlocal dsa_helper_context, last_dsa_unprompted_review_at
            candidate_id = candidate_details.get("candidate_id")
            if not interview_session_id or not candidate_id:
                return
            question = dsa_session_service.get_question(interview_session_id) or {}
            previous_observation = {
                **(dsa_helper_context.get("latest_code_observation") or {}),
                "same_code_revision": dsa_helper_context.get("latest_code_observation_revision") == code_revision,
                "seconds_since_previous_observation": round(
                    max(0.0, time.time() - float(dsa_helper_context.get("latest_code_observation_at") or time.time())),
                    1,
                ),
            }

            def observe_and_store() -> Optional[dict]:
                observation = local_dsa_helper_service.analyze_code_snapshot(
                    question=question,
                    code=code_text,
                    explanation=explanation_text,
                    language=language,
                    previous_observation=previous_observation,
                )
                if not observation:
                    return None
                db_note = observation.get("planner_note") or observation.get("progress_state") or "DSA code observation captured."
                append_behavior_raw(
                    candidate_id=candidate_id,
                    session_id=interview_session_id,
                    interview_type=interview_type,
                    observation_type="dsa_code_observation",
                    raw_text=db_note,
                    structured={
                        **observation,
                        "language": language,
                        "code_revision": code_revision,
                        "code_chars": len(code_text or ""),
                        "explanation_chars": len(explanation_text or ""),
                        "source": "thirty_second_local_dsa_snapshot",
                    },
                )
                return observation

            observation = await asyncio.to_thread(observe_and_store)
            if not observation:
                return
            log_event(
                session_id=interview_session_id,
                event_type="dsa_observer_analysis",
                actor="system",
                payload={"code_revision": code_revision, "analysis": observation},
            )
            if code_revision != str(latest_code_snapshot.get("revision") or ""):
                logger.info("[Voice] Stored but did not surface stale DSA observation revision=%s", code_revision)
                return
            dsa_helper_context = {
                **dsa_helper_context,
                "latest_code_observation": observation,
                "latest_code_observation_at": time.time(),
                "latest_code_observation_revision": code_revision,
                "code_revision": code_revision,
            }
            schedule_live_state_update("dsa_code_analysis")
            now = time.time()
            should_surface = (
                observation.get("should_intervene")
                and observation.get("safe_hint")
                and now - last_dsa_unprompted_review_at >= 90
            )
            if not should_surface:
                return
            if session_closing.is_set():
                return
            last_dsa_unprompted_review_at = now
            await invoke_dsa_planner_event(
                {
                    "type": "observer_intervention",
                    "code_revision": code_revision,
                    "analysis": observation,
                    "instruction": (
                        "The independent private DSA observer recommends an intervention. Validate it against the current code and conversation. "
                        "Speak only if the issue is still present and one mild hint would improve the interview; otherwise remain silent."
                    ),
                },
                trace_phase="dsa_observer_intervention",
            )

        async def prepare_dsa_segment(reason: str, topic: Optional[dict] = None) -> dict:
            nonlocal dsa_phase, interview_phase, dsa_prep_started_at, dsa_prep_exchange_count, dsa_helper_context, dsa_prep_auto_open_task, dsa_post_submit_followup, dsa_post_submit_review
            nonlocal verbal_elapsed_base, verbal_clock_started
            if verbal_clock_started:
                verbal_elapsed_base += time.monotonic() - verbal_clock_started
                verbal_clock_started = None
            topic = topic or {}
            prepared_dsa = question_file.get("prepared_dsa") or {}
            question = prepared_dsa.get("question") or dsa_session_service.get_question(interview_session_id or 0)
            if question and interview_session_id and prepared_dsa.get("question"):
                await asyncio.to_thread(
                    dsa_session_service.register_prepared_question,
                    session_id=interview_session_id,
                    question=question,
                )
            if not question and interview_session_id:
                preferred_topics = [
                    value for value in [
                        topic.get("topic"),
                        topic.get("round_name"),
                        topic.get("round_type"),
                    ]
                    if value
                ]
                question = await asyncio.to_thread(
                    dsa_session_service.select_question,
                    session_id=interview_session_id,
                    company=job_details.get("company") or question_file.get("company"),
                    difficulty=topic.get("difficulty") or topic.get("level") or "medium",
                    preferred_topics=preferred_topics,
                )
            question = question or {}
            question_brief = prepared_dsa.get("question_brief") or await asyncio.to_thread(
                local_dsa_helper_service.analyze_question,
                question,
            )
            dsa_helper_context = {
                **dsa_helper_context,
                "question": question,
                "question_brief": question_brief,
                "selected_difficulty": prepared_dsa.get("selected_difficulty") or question.get("difficulty") or "medium",
                "prep_reason": reason,
                "prep_topic": topic,
            }
            dsa_phase = "pre_coding"
            interview_phase = "dsa"
            dsa_post_submit_followup = ""
            dsa_post_submit_review = {}
            dsa_prep_started_at = time.time()
            dsa_prep_exchange_count = 0
            if dsa_prep_auto_open_task and not dsa_prep_auto_open_task.done():
                dsa_prep_auto_open_task.cancel()

            async def auto_open_after_buffer() -> None:
                try:
                    await asyncio.sleep(60)
                    await maybe_open_dsa_workspace_after_prep()
                except asyncio.CancelledError:
                    return

            dsa_prep_auto_open_task = asyncio.create_task(auto_open_after_buffer())
            if interview_session_id:
                log_event(
                    session_id=interview_session_id,
                    event_type="dsa_prepared",
                    actor="system",
                    payload={
                        "reason": reason,
                        "question_id": question.get("question_id"),
                        "title": question.get("title"),
                        "helper_source": question_brief.get("source"),
                    },
                )
            return question

        async def maybe_open_dsa_workspace_after_prep(planner_decision: Optional[dict] = None) -> None:
            if dsa_phase != "pre_coding" or dsa_mode_active:
                return
            elapsed = time.time() - (dsa_prep_started_at or time.time())
            should_open = bool((planner_decision or {}).get("open_workspace")) or elapsed >= 60
            if should_open:
                await emit_mode_switch("dsa_prep_complete", dsa_helper_context.get("prep_topic") or {})

        async def emit_mode_switch(reason: str, topic: Optional[dict] = None, *, send_intro: bool = True):
            nonlocal dsa_mode_active, dsa_phase, interview_phase, dsa_helper_context, dsa_prep_auto_open_task
            topic = topic or {}
            prepared_dsa = question_file.get("prepared_dsa") or {}
            question = prepared_dsa.get("question") or dsa_session_service.get_question(interview_session_id or 0)
            if question and interview_session_id and prepared_dsa.get("question"):
                await asyncio.to_thread(
                    dsa_session_service.register_prepared_question,
                    session_id=interview_session_id,
                    question=question,
                )
            if not question and interview_session_id:
                preferred_topics = [
                    value for value in [
                        topic.get("topic"),
                        topic.get("round_name"),
                        topic.get("round_type"),
                    ]
                    if value
                ]
                question = await asyncio.to_thread(
                    dsa_session_service.select_question,
                    session_id=interview_session_id,
                    company=job_details.get("company") or question_file.get("company"),
                    difficulty=topic.get("difficulty") or topic.get("level") or "medium",
                    preferred_topics=preferred_topics,
                )
            question = question or {}
            if question and not dsa_helper_context.get("question_brief"):
                question_brief = prepared_dsa.get("question_brief") or await asyncio.to_thread(
                    local_dsa_helper_service.analyze_question,
                    question,
                )
                dsa_helper_context = {**dsa_helper_context, "question": question, "question_brief": question_brief}
            else:
                dsa_helper_context = {**dsa_helper_context, "question": question or dsa_helper_context.get("question", {})}
            difficulty = (question.get("difficulty") or "medium").strip().lower()
            duration_minutes = 15
            payload = {
                "target_mode": "leetcode",
                "reason": reason,
                "round_key": topic.get("round_key"),
                "round_name": topic.get("topic") or topic.get("round_name"),
                "question": {
                    "question_id": question.get("question_id"),
                    "title": question.get("title") or "Coding Problem",
                    "difficulty": question.get("difficulty"),
                    "topics": question.get("topics") or [],
                    "content": question.get("content") or "",
                    "signature": question.get("signature") or "",
                    "examples": question.get("examples") or [],
                    "constraints": question.get("constraints") or [],
                    "starter_code": question.get("starter_code") or {},
                    "followup": question.get("followup") or "",
                    "test_cases_available": bool(question.get("test_cases") or question.get("test_cases_available")),
                    "visible_test_cases": question.get("visible_test_cases") or [],
                },
                "supported_languages": ["python", "java"],
                "submit_limit": 5,
                "duration_minutes": duration_minutes,
                "remaining_seconds": int(budget.remaining("coding")),
            }
            websocket.mode_ack.clear()
            await _send(websocket, {"type": "mode_switch", **payload}, ws_lock)
            await _send(websocket, {"type": "mode_switch_ack_required", "target_mode": "leetcode"}, ws_lock)
            try:
                await asyncio.wait_for(websocket.mode_ack.wait(), timeout=8)
            except asyncio.TimeoutError:
                await _send(websocket, {"type": "status", "state": "error",
                    "message": "The coding workspace did not confirm readiness. Please reconnect."}, ws_lock)
                await raw_websocket.close(code=1011)
                raise RuntimeError("Coding workspace readiness was not acknowledged")
            if send_intro:
                await _send(
                    websocket,
                    {
                        "type": "dsa_intro",
                        "message": "We are switching into the coding workspace. Talk through your approach while you work.",
                        "duration_minutes": duration_minutes,
                    },
                    ws_lock,
                )
            if interview_session_id:
                log_event(session_id=interview_session_id, event_type="mode_switch", actor="system", payload=payload)
            dsa_mode_active = True
            dsa_phase = "coding"
            interview_phase = "dsa"
            budget.switch("coding")
            if dsa_prep_auto_open_task and not dsa_prep_auto_open_task.done():
                dsa_prep_auto_open_task.cancel()

        raw_websocket = websocket

        async def immediate_interrupt():
            nonlocal ai_is_speaking, pending_answer_prefix, pending_retry_base_state
            nonlocal final_graph_state, accepted_graph_state
            ai_is_speaking = False
            if active_spoken_answer_text:
                pending_answer_prefix = active_spoken_answer_text
                pending_retry_base_state = active_spoken_retry_base_state
                final_graph_state = pending_retry_base_state or final_graph_state
                accepted_graph_state = pending_retry_base_state or accepted_graph_state
            # The reader has its own context: bypass the superseded sender epoch.
            await _send(raw_websocket, {"type": "clear", "response_id": websocket.last_response_id}, ws_lock)
            await _send(raw_websocket, {"type": "status", "state": "listening", "message": "Listening to your added answer..."}, ws_lock)
            schedule_runtime_checkpoint("candidate_interrupt")

        async def immediate_audio_done():
            nonlocal ai_is_speaking, active_spoken_answer_text, active_spoken_retry_base_state
            ai_is_speaking = False
            active_spoken_answer_text = ""
            active_spoken_retry_base_state = None
            await _send(raw_websocket, {"type": "status", "state": "listening", "message": "Your turn"}, ws_lock)

        async def immediate_audio_started(response_id):
            if interview_session_id:
                log_event(session_id=interview_session_id, event_type="audio_playback_started", actor="frontend",
                    payload={"response_id": response_id, "source": "browser_playing_ack",
                        "response_to_playback_ms": round((time.monotonic() - websocket.response_started.get(response_id, time.monotonic())) * 1000),
                        "last_speech_to_playback_ms": round((time.monotonic() - latency_origins[response_id]) * 1000) if response_id in latency_origins else None})

        websocket = SessionTransport(raw_websocket, immediate_interrupt, immediate_audio_done,
            streaming_audio=raw_websocket.query_params.get("streaming_audio") == "true", on_audio_started=immediate_audio_started)
        websocket.start()

        async def drain_pending_interrupts() -> bool:
            interrupted = websocket.interrupted
            websocket.interrupted = False
            return interrupted

        def mark_speaking():
            nonlocal ai_is_speaking, ai_speak_start_time, ai_speak_expected_duration
            ai_is_speaking = True
            ai_speak_start_time = time.time()
            ai_speak_expected_duration = 60.0

        async def review_partial_audio(pcm: bytes, question: str, duration: float) -> dict:
            partial = await asyncio.to_thread(self._transcribe, pcm)
            pcm = b""
            if not partial.strip():
                return {"action": "continue"}
            return await asyncio.to_thread(review_long_answer, question, partial, duration)

        async def recognition_failed():
            nonlocal recognizer
            previous, recognizer = recognizer, None
            websocket.audio_sink = None
            await _send(raw_websocket, {"type": "service_degraded", "service": "recognition",
                "message": "Cloud recognition unavailable; continuing with local recognition."}, ws_lock)
            if recognition_buffer:
                websocket.queue.put_nowait({"bytes": bytes(recognition_buffer)})
                websocket.queued_audio += 1
                recognition_buffer.clear()
            if previous: await previous.close()

        async def recognition_result(result):
            text = result["text"]
            identity = f"{runtime_owner.get('connection_id', thread_id)}:{result['turn_index']}"
            if not result["final"]:
                await _send(raw_websocket, {"type": "transcript_partial", "turn_id": identity, "revision": 0, "text": text}, ws_lock)
                return
            recognition_buffer.clear()
            words = result.get("words") or []
            websocket.queue.put_nowait({"bytes": b"\0" * 2560, "committed_transcript": text,
                "turn_id": identity, "words": words, "last_voiced_at": last_voiced_at})
            websocket.queued_audio += 1

        async def cloud_audio(pcm):
            nonlocal last_voiced_at
            if not recognizer: return
            if len(pcm) % 2: return
            values = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
            if values.size and float(np.sqrt(np.mean(values ** 2))) > ENERGY_THRESHOLD:
                last_voiced_at = time.monotonic()
            recognition_buffer.extend(pcm)
            if len(recognition_buffer) > 32_000 * 900:
                await recognition_failed()
                return
            try:
                for offset in range(0, len(pcm), 2560):
                    await asyncio.wait_for(recognizer.send(pcm[offset:offset + 2560]), 0.5)
            except Exception:
                await recognition_failed()

        async def deadline_loop():
            nonlocal final_graph_state, accepted_graph_state, dsa_phase, dsa_mode_active, interview_phase
            nonlocal closing_audio, graph_config, thread_id
            last_second = -1
            last_owner_check = time.monotonic()
            while not session_closing.is_set():
                await asyncio.sleep(0.25)
                if runtime_owner and time.monotonic() - last_owner_check >= 5:
                    last_owner_check = time.monotonic()
                    if not await asyncio.to_thread(is_runtime_owner, interview_session_id, runtime_owner["connection_id"]):
                        session_closing.set()
                        await raw_websocket.close(code=1012)
                        return
                if budget.phase == "idle": continue
                remaining = budget.remaining()
                second = int(remaining)
                if second != last_second:
                    last_second = second
                    await _send(raw_websocket, {"type": "time_budget", **budget.snapshot(), "remaining_seconds": second}, ws_lock)
                if remaining > 15: continue
                phase = budget.phase
                websocket.epoch += 1
                for response in list(websocket.responses): response.cancel()
                send_epoch.set(websocket.epoch)
                await _send(raw_websocket, {"type": "clear"}, ws_lock)
                state = dict(accepted_graph_state or final_graph_state or {})
                topics = ordered_topics(question_file)
                current = int(state.get("current_topic_index") or 0)
                coverage = state.get("topic_coverage") or {}
                choices = [i for i, t in enumerate(topics) if
                    (interview_type != "company" or i > current) and
                    (coverage.get(str(i)) or {}).get("status") not in {"answered", "declined"} and
                    topic_requires_dsa(t) == (phase == "verbal")]
                next_phase = "coding" if phase == "verbal" else "verbal"
                if interview_type in {"hybrid", "company"} and choices and budget.remaining(next_phase) > 15:
                    target = choices[0]
                    budget.switch("idle")
                    state.update(current_topic_index=target, is_complete=False, route="next_topic",
                        dsa_phase="idle" if next_phase == "coding" else "complete", interview_phase="dsa" if next_phase == "coding" else "normal")
                    final_graph_state = accepted_graph_state = state
                    branch_graph_thread_for_retry()
                    await asyncio.to_thread(seed_interview_graph, state, graph_config)
                    if next_phase == "coding":
                        await prepare_dsa_segment("verbal_time_budget", topics[target])
                        await emit_mode_switch("verbal_time_budget", topics[target])
                    else:
                        dsa_phase, dsa_mode_active, interview_phase = "complete", False, "normal"
                        await _send(raw_websocket, {"type": "dsa_segment_complete", "next_action": "continue_normal", "message": "Coding time is complete."}, ws_lock)
                        budget.switch("verbal")
                        question = topics[target].get("primary_question") or f"Describe a practical decision involving {topics[target].get('topic')}."
                        state["messages"] = [*(state.get("messages") or []), {"role": "model", "content": question}]
                        branch_graph_thread_for_retry()
                        await asyncio.to_thread(seed_interview_graph, state, graph_config)
                        await _send_streamed_text(websocket, role="ai", text=question, lock=ws_lock)
                        await self._speak_and_send(websocket, question, ws_lock)
                    schedule_runtime_checkpoint("phase_time_budget")
                    continue
                session_closing.set()
                state.update(is_complete=True, route="end", time_budget=budget.snapshot())
                final_graph_state = accepted_graph_state = state
                await _send_streamed_text(raw_websocket, role="ai", text=CLOSING_TEXT, lock=ws_lock)
                if not closing_audio and closing_audio_task and closing_audio_task.done():
                    closing_audio = closing_audio_task.result()
                if closing_audio:
                    response_id = websocket.response_id()
                    await _send(raw_websocket, {"type": "audio", "response_id": response_id, "sequence": 0,
                        "segmented": False, "data": closing_audio}, ws_lock)
                    await websocket.wait_playback(timeout=min(12, max(0.1, budget.remaining(phase))))
                schedule_runtime_checkpoint("time_budget_complete")
                if interview_session_id:
                    log_event(session_id=interview_session_id, event_type="ai_text", actor="ai", payload={"text": CLOSING_TEXT, "reason": "time_budget"})
                await _send(raw_websocket, {"type": "interview_complete", "message": "Interview complete. Your report is being prepared."}, ws_lock)
                await raw_websocket.close(code=1000)
                return

        try:
            closing_audio_task = asyncio.create_task(prepare_opening_audio(CLOSING_TEXT)) if not closing_audio else None
            if enabled("INTERVIEW_STREAMING_STT_ENABLED") and os.getenv("DEEPGRAM_API_KEY") and raw_websocket.query_params.get("cloud_audio") == "true":
                recognizer = FluxRecognitionSession(recognition_result, recognition_failed, (resume_profile.get("skills") or []))
                try:
                    await asyncio.wait_for(recognizer.connect(), 3)
                    websocket.audio_sink = cloud_audio
                except Exception:
                    await recognition_failed()
            elif raw_websocket.query_params.get("cloud_audio") == "true":
                await _send(raw_websocket, {"type": "service_degraded", "service": "recognition", "message": "Using local recognition; streaming recognition is not configured."}, ws_lock)
            deadline_task = asyncio.create_task(deadline_loop())
            keepalive_task = asyncio.create_task(_keepalive_loop(websocket, stop_keepalive, ws_lock))
            event_writer_task = asyncio.create_task(event_writer_loop())
            insight_buffer_task = asyncio.create_task(insight_buffer_loop())
            if interview_session_id:
                await asyncio.to_thread(mark_session_started, interview_session_id)
                log_event(
                    session_id=interview_session_id,
                    event_type="session_started",
                    actor="system",
                    payload={"interview_type": interview_type, "mode_config": mode_config, "interview_preferences": interview_preferences},
                )
                schedule_live_state_update("session_started")

            # ── Initial Greeting via LangGraph ────────────────────
            first_topic = (ordered_topics(question_file) or [{}])[0]
            if not restored_graph_state and (
                interview_type == "leetcode"
                or (interview_type == "company" and topic_requires_dsa(first_topic))
            ):
                start_reason = "leetcode_mode_start" if interview_type == "leetcode" else "company_first_round_dsa"
                await prepare_dsa_segment(start_reason, first_topic)
                await emit_mode_switch(start_reason, first_topic, send_intro=False)

            logger.info("[Voice] Invoking graph for greeting (empty messages)...")
            await _send(websocket, {
                "type": "status",
                "message": "AI Interviewer is preparing...",
                "state": "thinking"
            }, ws_lock)

            t0 = time.time()
            try:
                if restored_graph_state:
                    greeting_result = restored_graph_state
                    active_index = int(restored_graph_state.get("current_topic_index", 0) or 0)
                    topics = ordered_topics(question_file)
                    active_topic = topics[active_index] if active_index < len(topics) else {}
                    greeting = (
                        f"Welcome back. We'll continue with {active_topic.get('topic') or active_topic.get('round_name') or 'your current interview round'}."
                    )
                    await _send(
                        websocket,
                        {
                            "type": "session_restored",
                            "messages": restored_graph_state.get("messages") or [],
                            "current_round_index": active_index,
                            "current_round": active_topic,
                            "round_summaries": restored_graph_state.get("round_summaries") or [],
                        },
                        ws_lock,
                    )
                    if dsa_phase in {"pre_coding", "coding", "post_submit"}:
                        await emit_mode_switch("session_restored", active_topic, send_intro=False)
                else:
                    greeting_result = await asyncio.wait_for(
                        asyncio.to_thread(
                            invoke_interview_graph,
                            {
                            "messages": [],
                            "resume_profile": resume_profile,
                            "question_file": question_file,
                            "mode_config": mode_config,
                            "candidate_memory": candidate_memory,
                            "round_summaries": [],
                            "dsa_phase": dsa_phase,
                            "interview_phase": interview_phase,
                            "dsa_helper_context": dsa_helper_context,
                            "dsa_prep_exchange_count": dsa_prep_exchange_count,
                            "last_planner_spoke_at": last_planner_spoke_at,
                            "job_details": job_details,
                            "resume_review": resume_review or {},
                            "candidate_name": candidate_name,
                            "current_topic_index": 0,
                            "current_topic_turn": 0,
                            "current_topic_score": 0,
                            "grader_reasoning": "",
                            "planner_instruction": "",
                            "planner_event": {},
                            "planner_action": "",
                            "planner_response": "",
                            "planner_decision": {},
                            "is_complete": False,
                            "next_action": "",
                            "evaluation_notes": [],
                            "interview_preferences": interview_preferences,
                            "verbal_elapsed_seconds": verbal_elapsed_base,
                            "route": "",
                            },
                            graph_config,
                            trace_metadata=graph_trace_metadata("greeting"),
                        ),
                        timeout=45.0,
                    )
                    greeting = greeting_result["messages"][-1]["content"]
                final_graph_state = greeting_result
                accepted_graph_state = greeting_result
                elapsed = round(time.time() - t0, 2)
                logger.info(f"[Voice] Greeting generated in {elapsed}s: '{greeting[:80]}...'")

            except asyncio.TimeoutError:
                logger.error("[Voice] Greeting generation timed out after 45s, using fallback.")
                greeting = f"Hello {candidate_name}! Welcome to your interview for the {job_title} position. Let's get started -- could you please introduce yourself briefly?"
            except Exception as e:
                logger.error(f"[Voice] Greeting error: {type(e).__name__}: {e}")
                greeting = f"Hello {candidate_name}! Welcome to your interview for the {job_title} position. Let's get started -- could you please introduce yourself briefly?"

            greeting_interrupted = websocket.interrupted
            send_epoch.set(websocket.epoch)
            try:
                await _send_streamed_text(websocket, role="ai", text=greeting, lock=ws_lock)
            except TurnSuperseded:
                greeting_interrupted = True
                send_epoch.set(websocket.epoch)
            await append_interview_memory_event("ai", greeting, {"phase": "greeting"})
            schedule_runtime_checkpoint("greeting_or_resume")
            if interview_session_id:
                log_event(
                    session_id=interview_session_id,
                    event_type="ai_text",
                    actor="ai",
                    payload={"text": greeting, "phase": "greeting"},
                )

            ai_is_speaking = True
            ai_speak_start_time = time.time()
            ai_speak_expected_duration = len(greeting) / 10.0 + 5.0
            if budget.phase == "idle": budget.switch("coding" if dsa_mode_active else "verbal")
            if greeting_interrupted:
                success = False
            elif opening_audio and not restored_graph_state:
                response_id = websocket.response_id()
                await _send(websocket, {"type": "status", "state": "speaking", "message": "Interviewer speaking"}, ws_lock)
                await _send(websocket, {"type": "audio", "data": opening_audio, "response_id": response_id,
                    "sequence": 0, "segmented": False}, ws_lock)
                success = True
            else:
                try:
                    success = await self._speak_and_send(websocket, greeting, ws_lock)
                except TurnSuperseded:
                    send_epoch.set(websocket.epoch)
                    success = False
            if not success:
                ai_is_speaking = False

            # ── Main Message Loop ─────────────────────────────────
            while True:
                message = await websocket.receive()
                if session_closing.is_set(): break

                # ── Text / Control Messages ───────────────────────
                if "text" in message:
                    try:
                        data = json.loads(message["text"])
                    except json.JSONDecodeError:
                        continue

                    msg_type = data.get("type")

                    if msg_type == "audio_done":
                        # Client finished playing the AI audio.
                        # NOW it's safe to re-enable the microphone listener.
                        ai_is_speaking = False
                        active_spoken_answer_text = ""
                        active_spoken_retry_base_state = None
                        logger.debug("[Voice] Client confirmed audio_done. Listening enabled.")
                        await _send(websocket, {
                            "type": "status",
                            "message": "Your turn -- please speak now",
                            "state": "listening"
                        }, ws_lock)

                    elif msg_type == "interrupt":
                        # Barge-in: user spoke while AI was playing
                        ai_is_speaking = False
                        if active_spoken_answer_text:
                            pending_answer_prefix = active_spoken_answer_text
                            pending_retry_base_state = active_spoken_retry_base_state
                            final_graph_state = pending_retry_base_state or final_graph_state
                            accepted_graph_state = pending_retry_base_state or accepted_graph_state
                            logger.info("[Voice] Barge-in will amend previous candidate answer and retry graph turn.")
                        logger.info("[Voice] Barge-in interrupt received.")
                        await _send(websocket, {"type": "clear"}, ws_lock)
                        await _send(websocket, {
                            "type": "status",
                            "message": "Listening to your added answer...",
                            "state": "listening"
                        }, ws_lock)

                    elif msg_type == "pong":
                        # Client acknowledged our keepalive ping - nothing to do
                        pass

                    elif msg_type == "mode_switch_ack":
                        if interview_session_id:
                            log_event(
                                session_id=interview_session_id,
                                event_type="mode_switch_ack",
                                actor="frontend",
                                payload={"target_mode": data.get("target_mode", "leetcode")},
                            )

                    elif msg_type == "code_snapshot":
                        if interview_session_id:
                            code_text = data.get("code", "") or ""
                            explanation_text = data.get("explanation", "") or ""
                            language = data.get("language", "python")
                            code_revision = dsa_code_revision(code_text, explanation_text, language)
                            previous_revision = str(latest_code_snapshot.get("revision") or "")
                            latest_code_snapshot = {
                                "code": code_text,
                                "explanation": explanation_text,
                                "language": language,
                                "revision": code_revision,
                            }
                            dsa_helper_context = {
                                **dsa_helper_context,
                                "current_code": code_text,
                                "current_explanation": explanation_text,
                                "current_language": language,
                                "code_revision": code_revision,
                            }
                            schedule_live_state_update("code_snapshot")
                            revision_changed = code_revision != previous_revision
                            now = time.time()
                            should_observe = revision_changed or (
                                now - last_dsa_observer_started_at >= 60
                                and code_revision == last_dsa_observer_revision
                            )
                            if revision_changed:
                                snapshot_task = asyncio.create_task(
                                    asyncio.to_thread(
                                        dsa_session_service.snapshot_code,
                                        session_id=interview_session_id,
                                        code=code_text,
                                        explanation=explanation_text,
                                        language=language,
                                        code_revision=code_revision,
                                    )
                                )
                                persistence_tasks.add(snapshot_task)
                                snapshot_task.add_done_callback(lambda done: persistence_tasks.discard(done))
                            if should_observe:
                                last_dsa_observer_started_at = now
                                last_dsa_observer_revision = code_revision
                                observer_task = asyncio.create_task(
                                    run_dsa_snapshot_observer(
                                        code_text=code_text,
                                        explanation_text=explanation_text,
                                        language=language,
                                        code_revision=code_revision,
                                    )
                                )
                                dsa_observer_tasks.add(observer_task)
                                observer_task.add_done_callback(lambda done: dsa_observer_tasks.discard(done))
                            await _send(
                                websocket,
                                {
                                    "type": "dsa_timer_update",
                                    "message": "Code progress captured for private interviewer review.",
                                },
                                ws_lock,
                            )

                    elif msg_type in {"run_code", "submit_code"}:
                        if interview_session_id:
                            code_text = data.get("code", "") or ""
                            explanation_text = data.get("explanation", "") or ""
                            language = data.get("language", "python")
                            code_revision = dsa_code_revision(code_text, explanation_text, language)
                            if dsa_phase == "post_submit":
                                await _send(
                                    websocket,
                                    {
                                        "type": "dsa_review",
                                        "kind": "post_submit_pending",
                                        "result": {
                                            "status": "post_submit_discussion",
                                            "all_passed": True,
                                            "message": "Your solution has already passed. Answer the interviewer's final question to complete this round.",
                                        },
                                    },
                                    ws_lock,
                                )
                                continue
                            latest_code_snapshot = {
                                "code": code_text,
                                "explanation": explanation_text,
                                "language": language,
                                "revision": code_revision,
                            }
                            dsa_helper_context = {
                                **dsa_helper_context,
                                "current_code": code_text,
                                "current_explanation": explanation_text,
                                "current_language": language,
                                "code_revision": code_revision,
                            }
                            schedule_live_state_update(msg_type)
                            # Remote execution can take a few seconds. Keep the WebSocket loop free
                            # so audio, pings, and interruption events are not stalled by a code run.
                            result = await asyncio.to_thread(
                                dsa_session_service.run_code,
                                session_id=interview_session_id,
                                code=code_text,
                                explanation=explanation_text,
                                language=language,
                                submit=msg_type == "submit_code",
                                langfuse_session_id=langfuse_session_id,
                            )
                            public_result = dsa_session_service.candidate_result(
                                result,
                                submit=msg_type == "submit_code",
                            )
                            await _send(
                                websocket,
                                {
                                    "type": "dsa_review",
                                    "kind": "submit_result" if msg_type == "submit_code" else "run_result",
                                    "action": "submit" if msg_type == "submit_code" else "run",
                                    "final_submission": bool(msg_type == "submit_code" and result.get("all_passed")),
                                    "result": public_result,
                                },
                                ws_lock,
                            )
                            append_raw_observation(
                                "dsa_submit" if msg_type == "submit_code" else "dsa_run",
                                result.get("message", "DSA code execution result received."),
                                {
                                    "language": language,
                                    "status": result.get("status"),
                                    "all_passed": result.get("all_passed"),
                                    "submit_count": result.get("submit_count"),
                                    "submit_limit": result.get("submit_limit"),
                                },
                            )
                            current_question = dsa_session_service.get_question(interview_session_id) or dsa_helper_context.get("question") or {}
                            if result.get("all_passed") and msg_type == "submit_code":
                                helper_query = {
                                    "has_signal": False,
                                    "safe_to_show": "",
                                    "planner_note": "A dedicated post-submit review will decide the final discussion.",
                                    "source": "post_submit_review",
                                }
                            else:
                                try:
                                    helper_query = await asyncio.wait_for(
                                        asyncio.to_thread(
                                            local_dsa_helper_service.planner_query,
                                            task="run_submit_interviewer_feedback",
                                            question=current_question,
                                            code=code_text,
                                            transcript="",
                                            extra_context={
                                                "event": msg_type,
                                                "execution_result": result,
                                                "latest_code_observation": dsa_helper_context.get("latest_code_observation"),
                                            },
                                        ),
                                        timeout=6.0,
                                    )
                                except asyncio.TimeoutError:
                                    helper_query = {
                                        "has_signal": False,
                                        "safe_to_show": "",
                                        "planner_note": "Local DSA helper timed out after run/submit.",
                                        "source": "timeout",
                                    }
                            dsa_helper_context = {
                                **dsa_helper_context,
                                "latest_planner_query": helper_query,
                                "latest_execution_result": result,
                                "code_revision": code_revision,
                            }
                            if result.get("all_passed") and msg_type == "submit_code":
                                selected_difficulty = str(
                                    current_question.get("difficulty")
                                    or (dsa_helper_context.get("prep_topic") or {}).get("difficulty")
                                    or (dsa_helper_context.get("prep_topic") or {}).get("level")
                                    or "medium"
                                ).lower()
                                try:
                                    post_submit_review = await asyncio.wait_for(
                                        asyncio.to_thread(
                                            local_dsa_helper_service.review_successful_submission,
                                            question=current_question,
                                            code=code_text,
                                            explanation=explanation_text,
                                            language=language,
                                            selected_difficulty=selected_difficulty,
                                            latest_observation=dsa_helper_context.get("latest_code_observation"),
                                        ),
                                        timeout=6.0,
                                    )
                                except asyncio.TimeoutError:
                                    post_submit_review = {
                                        "has_signal": False,
                                        "needs_optimization_discussion": False,
                                        "followup_kind": "approach_and_complexity",
                                        "followup_question": "All tests pass. Briefly walk me through your approach and its time and space complexity.",
                                        "planner_note": "Post-submit helper timed out; use the safe final discussion.",
                                        "source": "timeout",
                                    }
                                dsa_post_submit_review = post_submit_review
                                dsa_post_submit_followup = str(
                                    post_submit_review.get("followup_question")
                                    or "All tests pass. Briefly walk me through your approach and its time and space complexity."
                                ).strip()
                                dsa_phase = "post_submit"
                                dsa_helper_context = {
                                    **dsa_helper_context,
                                    "latest_planner_query": helper_query,
                                    "post_submit_review": post_submit_review,
                                    "selected_difficulty": selected_difficulty,
                                }
                                log_event(
                                    session_id=interview_session_id,
                                    event_type="dsa_post_submit_review_requested",
                                    actor="system",
                                    payload={
                                        "selected_difficulty": selected_difficulty,
                                        "followup_kind": post_submit_review.get("followup_kind"),
                                        "needs_optimization_discussion": post_submit_review.get("needs_optimization_discussion"),
                                        "helper_source": post_submit_review.get("source"),
                                    },
                                )
                            planner_event_type = "post_submit" if result.get("all_passed") and msg_type == "submit_code" else "execution_feedback"
                            planner_instruction = (
                                f"The final submission passed. Ask exactly this one final discussion and do not add another question: {dsa_post_submit_followup}"
                                if planner_event_type == "post_submit"
                                else (
                                    "The code execution result has been analyzed privately. Decide whether one concise response is useful now. "
                                    "For a failure, ground the response in the diagnosis and give only one next debugging direction. "
                                    "Never reveal hidden test inputs, expected values, actual values, or generated harness details. "
                                    "For a passing sample Run, briefly distinguish it from final Submit."
                                )
                            )
                            await invoke_dsa_planner_event(
                                {
                                    "type": planner_event_type,
                                    "event": msg_type,
                                    "code_revision": code_revision,
                                    "execution_result": public_result,
                                    "analysis": post_submit_review if planner_event_type == "post_submit" else helper_query,
                                    "instruction": planner_instruction,
                                },
                                trace_phase=f"dsa_{planner_event_type}",
                            )

                    elif msg_type == "dsa_done":
                        current_index = int((final_graph_state or accepted_graph_state or {}).get("current_topic_index", 0) or 0)
                        next_action, ordered_next_index = await decide_dsa_continuation(current_index)
                        can_continue_ordered_flow = ordered_next_index is not None
                        if interview_session_id:
                            await asyncio.to_thread(
                                dsa_session_service.snapshot_code,
                                session_id=interview_session_id,
                                code=data.get("code", ""),
                                explanation=data.get("explanation", ""),
                                language=data.get("language", "python"),
                            )
                        payload = (
                            await asyncio.to_thread(
                                dsa_session_service.complete_segment,
                                session_id=interview_session_id,
                                next_action=next_action,
                            )
                            if interview_session_id
                            else {"next_action": next_action, "message": "DSA segment complete."}
                        )
                        await _send(websocket, {"type": "dsa_segment_complete", **payload}, ws_lock)
                        append_raw_observation(
                            "dsa_segment_complete",
                            payload.get("message", "Candidate completed the DSA segment."),
                            {"next_action": payload.get("next_action"), "language": data.get("language", "python")},
                        )
                        if can_continue_ordered_flow:
                            dsa_phase = "complete"
                            interview_phase = "normal"
                            dsa_mode_active = False
                            ordered_next_index, _ = stage_next_round_after_dsa()
                            hybrid_resume_pending = False
                            hybrid_resume_topic_index = None
                            await _send(
                                websocket,
                                {
                                    "type": "status",
                                    "message": "The DSA round is complete. We will continue with the next configured interview round.",
                                    "state": "listening",
                                },
                                ws_lock,
                            )
                            if ordered_next_index is not None:
                                await announce_next_round(ordered_next_index)
                        else:
                            dsa_phase = "complete"
                            interview_phase = "complete"
                            dsa_mode_active = False
                            await close_dsa_speech()
                            await _send(websocket, {"type": "interview_complete", "message": "Interview complete. Your report is being prepared."}, ws_lock)
                            break

                    elif msg_type == "candidate_note":
                        if interview_session_id:
                            log_event(
                                session_id=interview_session_id,
                                event_type="candidate_note",
                                actor="candidate",
                                payload={"text": data.get("text", "")},
                            )

                    # Ignore 'ping' type from client (shouldn't happen but just in case)

                # ── Binary Audio Chunks ───────────────────────────
                elif "bytes" in message:
                    committed = message.get("committed_transcript")
                    if ai_is_speaking:
                        if time.time() - ai_speak_start_time > ai_speak_expected_duration:
                            logger.info("[Voice] Server-side fallback: audio_done timeout reached. Ungating mic.")
                            ai_is_speaking = False
                            await _send(websocket, {
                                "type": "status",
                                "message": "Your turn -- please speak now",
                                "state": "listening"
                            }, ws_lock)
                        else:
                            # CRITICAL: Discard mic audio while AI is playing
                            # Prevents echo/TTS audio from triggering false VAD
                            continue

                    chunk = message["bytes"]
                    if len(chunk) == 0:
                        continue
                    if len(chunk) % 2: continue
                    chunk_ms = len(chunk) / 32.0
                    endpoint_ms = SILENCE_THRESHOLD * 256.0
                    if committed:
                        is_speaking = True
                        silence_elapsed_ms = endpoint_ms
                        last_voiced_at = message.get("last_voiced_at") or time.monotonic()

                    audio_arr = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
                    rms = float(np.sqrt(np.mean(audio_arr ** 2)))

                    # Update ambient noise estimate only during silence
                    if not is_speaking:
                        ambient_energy = AMBIENT_ALPHA * ambient_energy + (1 - AMBIENT_ALPHA) * rms

                    # Dynamic threshold: must be significantly louder than background
                    dynamic_threshold = max(ENERGY_THRESHOLD, ambient_energy * 3.0)

                    # Rare partial STT/semantic reviews run in the background, not
                    # on every frame or ordinary turn. Never redirect DSA coding.
                    duration_so_far = len(audio_buffer) / 32000
                    if partial_review_task and partial_review_task.done():
                        try:
                            review = partial_review_task.result()
                        except Exception:
                            review = {"action": "continue"}
                        partial_review_task = None
                        if is_speaking and partial_review_utterance == utterance_number and review.get("action") == "redirect":
                            redirect_instruction = (
                                "Gently focus this long answer. The private review recommends this short question: "
                                + str(review.get("question") or "") + ". Use the complete answer below; do not score its delivery."
                            )
                            await _send(websocket, {"type": "interviewer_redirect"}, ws_lock)
                            if interview_session_id:
                                log_event(session_id=interview_session_id, event_type="long_answer_redirect", actor="ai",
                                    payload={"reason": review.get("reason"), "duration_seconds": round(duration_so_far), "partial_transcript_retained": False})
                            # Preserve the entire answer; normal decision generation
                            # produces the actual focused question, rather than two replies.
                            rms = 0
                            silence_frames = SILENCE_THRESHOLD - 1
                            silence_elapsed_ms = endpoint_ms
                    if is_speaking and dsa_phase not in {"pre_coding", "coding", "post_submit"} and not partial_review_task and not redirect_instruction:
                        if duration_so_far >= 90 and duration_so_far - last_partial_review_seconds >= 90:
                            last_partial_review_seconds = duration_so_far
                            partial_review_utterance = utterance_number
                            history = (accepted_graph_state or final_graph_state or {}).get("messages") or []
                            question = next((m.get("content", "") for m in reversed(history) if m.get("role") != "user"), "")
                            partial_review_task = asyncio.create_task(review_partial_audio(bytes(audio_buffer[-2880000:]), question, duration_so_far))

                    if rms > dynamic_threshold:
                        # ── Speech detected ───────────────────────
                        if not is_speaking:
                            is_speaking = True
                            utterance_number += 1
                            last_partial_review_seconds = 0
                            redirect_instruction = ""
                            utterance_voiced_bytes = 0
                            utterance_pause_count = 0
                            utterance_longest_pause_frames = 0
                            silence_frames = 0
                            silence_elapsed_ms = 0
                            longest_pause_ms = 0
                            logger.info(f"[Voice] Speech start | rms={rms:.0f} | ambient={ambient_energy:.0f} | threshold={dynamic_threshold:.0f}")
                            await _send(websocket, {
                                "type": "status",
                                "message": "Listening to you...",
                                "state": "listening"
                            }, ws_lock)
                        utterance_longest_pause_frames = max(utterance_longest_pause_frames, silence_frames)
                        longest_pause_ms = max(longest_pause_ms, silence_elapsed_ms)
                        silence_frames = 0
                        silence_elapsed_ms = 0
                        last_voiced_at = time.monotonic()
                        utterance_voiced_bytes += len(chunk)
                        audio_buffer.extend(chunk)

                    elif is_speaking:
                        # ── Silence frames during speech window ───
                        silence_frames += 1
                        previous_silence = silence_elapsed_ms
                        silence_elapsed_ms += chunk_ms
                        if previous_silence < 700 <= silence_elapsed_ms:
                            utterance_pause_count += 1
                        audio_buffer.extend(chunk)

                        if silence_elapsed_ms >= endpoint_ms:
                            # ── End of utterance ──────────────────
                            is_speaking = False
                            silence_frames = 0
                            final_audio = bytes(audio_buffer)
                            t_utterance_end = time.monotonic()
                            was_redirected = bool(redirect_instruction)
                            audio_duration = max(0, len(final_audio) / 32000.0 - (silence_elapsed_ms / 1000 if not was_redirected else 0))
                            if committed and message.get("words"):
                                words = message["words"]
                                audio_duration = max(0, float(words[-1].get("end", 0)) - float(words[0].get("start", 0)))
                            silence_elapsed_ms = 0
                            audio_buffer.clear()
                            logger.info(f"[Voice] Utterance end | buffer={len(final_audio)} bytes")

                            await _send(websocket, {
                                "type": "status",
                                "message": "Transcribing your speech...",
                                "state": "processing"
                            }, ws_lock)

                            # ── Per-turn try/except: errors here should NOT kill the session ──
                            # Each turn is isolated so a transient API error just skips that turn.
                            live_response = None
                            try:
                                # Run Whisper in a thread (blocking, CPU-bound)
                                # The keepalive task keeps the WS alive during this
                                logger.info("[Voice] Starting transcription...")
                                t_stt = time.time()
                                transcription = committed or await asyncio.to_thread(self._transcribe, final_audio)
                                final_audio = b""  # Raw speech is never persisted or included in evidence.
                                stt_elapsed = round(time.time() - t_stt, 2)
                                logger.info(f"[Voice] Transcription ({stt_elapsed}s): '{transcription}'")

                                if not transcription.strip():
                                    logger.info("[Voice] Empty transcription (noise). Resuming listen.")
                                    await _send(websocket, {
                                        "type": "status",
                                        "message": "Didn't catch that. Please speak again.",
                                        "state": "listening"
                                    }, ws_lock)
                                    continue

                                raw_transcription = transcription.strip()
                                turn_base_state = accepted_graph_state or final_graph_state
                                answer_text = raw_transcription
                                if dsa_phase == "pre_coding":
                                    dsa_prep_exchange_count += 1
                                if dsa_phase in {"pre_coding", "coding", "post_submit"}:
                                    dsa_helper_context = {
                                        **dsa_helper_context,
                                        "current_code": latest_code_snapshot.get("code", ""),
                                        "current_explanation": latest_code_snapshot.get("explanation", ""),
                                        "current_language": latest_code_snapshot.get("language", "python"),
                                        "code_revision": latest_code_snapshot.get("revision", ""),
                                    }
                                dsa_live_instruction = ""
                                if dsa_phase == "post_submit":
                                    dsa_live_instruction = (
                                        "The candidate has submitted a correct solution and all tests passed. "
                                        "They are answering the one final interview question below. "
                                        "Acknowledge their answer naturally in one short sentence, then clearly close the interview. "
                                        "Do not ask another question. Do not ask to show, type, modify, run, or submit code.\n"
                                        f"Final question already asked: '{dsa_post_submit_followup}'\n"
                                        f"Private review: {json.dumps(dsa_post_submit_review, ensure_ascii=False)[:700]}"
                                    )
                                elif dsa_phase in {"pre_coding", "coding"}:
                                    current_question = dsa_helper_context.get("question") or dsa_session_service.get_question(interview_session_id or 0) or {}
                                    question_title = current_question.get("title") or "the coding problem"
                                    dsa_live_instruction = (
                                        f"You are running a live DSA interview for '{question_title}'.\n"
                                        "The candidate's speech comes to you first. Decide whether to remain silent, respond directly, or call the private DSA tool for technical judgment.\n"
                                        "Do not grade this as a normal topic interview or end the interview from this turn. The coding workspace is already visible.\n"
                                        "During coding, silence is the default; do not ask a follow-up merely because the candidate spoke."
                                    )
                                graph_input = {
                                    "messages": [{"role": "user", "content": answer_text}],
                                    "mode_config": mode_config,
                                    "candidate_memory": candidate_memory,
                                    "round_summaries": (final_graph_state or accepted_graph_state or {}).get("round_summaries") or [],
                                    "resume_review": resume_review or {},
                                    "dsa_phase": dsa_phase,
                                    "interview_phase": interview_phase,
                                    "dsa_helper_context": dsa_helper_context,
                                    "dsa_prep_exchange_count": dsa_prep_exchange_count,
                                    "last_planner_spoke_at": last_planner_spoke_at,
                                    "force_planner_only": bool(dsa_live_instruction),
                                    "planner_event": {
                                        "type": "candidate_turn",
                                        "candidate_text": answer_text,
                                        "code_revision": latest_code_snapshot.get("revision", ""),
                                    } if dsa_live_instruction else {},
                                    "planner_instruction": dsa_live_instruction or redirect_instruction,
                                    "route": "dsa_live" if dsa_live_instruction else "",
                                    "verbal_elapsed_seconds": budget.snapshot()["verbal_seconds"],
                                    "time_budget": budget.snapshot(),
                                    "interview_brief": question_file.get("interview_brief") or {},
                                    "conversation_ledger": (accepted_graph_state or {}).get("conversation_ledger") or {},
                                    "interview_preferences": interview_preferences,
                                    "delivery_observations": delivery_observations,
                                }
                                redirect_instruction = ""
                                if hybrid_resume_pending and hybrid_resume_topic_index is not None:
                                    graph_input.update(
                                        {
                                            "current_topic_index": hybrid_resume_topic_index,
                                            "current_topic_turn": 1,
                                            "current_topic_score": 0,
                                            "grader_reasoning": "",
                                            "dsa_phase": "complete",
                                            "interview_phase": "normal",
                                            "dsa_helper_context": {},
                                            "force_planner_only": False,
                                            "planner_event": {},
                                            "planner_instruction": "",
                                            "route": "",
                                        }
                                    )
                                    hybrid_resume_pending = False
                                    hybrid_resume_topic_index = None
                                    logger.info("[Voice] Resuming Hybrid normal flow at topic index %s", graph_input["current_topic_index"])
                                if resume_seed_pending:
                                    seeded_input = dict(restored_graph_state)
                                    seeded_input.update(
                                        {
                                            "resume_profile": resume_profile,
                                            "question_file": question_file,
                                            "job_details": job_details,
                                            "candidate_name": candidate_name,
                                        }
                                    )
                                    seeded_input["messages"] = [
                                        *(restored_graph_state.get("messages") or []),
                                        {"role": "user", "content": answer_text},
                                    ]
                                    seeded_input.update({key: value for key, value in graph_input.items() if key != "messages"})
                                    graph_input = seeded_input
                                    resume_seed_pending = False
                                    logger.info("[Voice] Seeded resumed LangGraph thread from durable state.")
                                graph_phase = "candidate_answer"
                                if pending_answer_prefix:
                                    answer_text = f"{pending_answer_prefix.strip()}\n\nAdditional answer after interruption: {raw_transcription}"
                                    graph_input = build_retry_state(pending_retry_base_state or turn_base_state, answer_text)
                                    branch_graph_thread_for_retry()
                                    graph_phase = "candidate_answer_amended_after_interrupt"
                                    logger.info("[Voice] Retrying graph turn with amended answer after interruption.")
                                    pending_answer_prefix = ""
                                    pending_retry_base_state = None

                                # Send the newly heard words to frontend chat; the graph sees the amended full answer.
                                answer_id = f"A{sum(m.get('role') == 'user' for m in (turn_base_state or {}).get('messages', [])) + 1}"
                                graph_input["messages"][-1]["answer_id"] = answer_id
                                await _send(websocket, {"type": "transcript_committed", "turn_id": message.get("turn_id") or answer_id,
                                    "answer_id": answer_id, "revision": 1, "text": raw_transcription}, ws_lock)
                                if interview_preferences.get("delivery_coaching"):
                                    delivery = {"answer_id": answer_id, "source": "derived_audio_measurement",
                                        "duration_seconds": round(audio_duration, 1), "word_count": len(raw_transcription.split()),
                                        "words_per_minute": round(len(raw_transcription.split()) * 60 / audio_duration) if audio_duration >= 5 else None,
                                        "voiced_seconds": round(utterance_voiced_bytes / 32000, 1),
                                        "pauses_over_0_7s": max(0, utterance_pause_count - (0 if was_redirected else 1)),
                                        "longest_pause_seconds": round(longest_pause_ms / 1000, 1),
                                        "includes_endpoint_silence": False,
                                        "limitations": "Approximate local VAD/STT measurements; not psychological confidence or technical ability."}
                                    delivery_observations.append(delivery)
                                    if interview_session_id:
                                        log_event(session_id=interview_session_id, event_type="delivery_observation", actor="system", payload=delivery)
                                await _send(websocket, {"type": "text", "role": "user", "text": raw_transcription}, ws_lock)
                                await append_interview_memory_event(
                                    "candidate",
                                    raw_transcription,
                                    {"stt_seconds": stt_elapsed, "amended_answer": answer_text != raw_transcription},
                                )
                                if interview_session_id:
                                    log_event(
                                        session_id=interview_session_id,
                                        event_type="user_text",
                                        actor="candidate",
                                        payload={
                                            "text": raw_transcription,
                                            "stt_seconds": stt_elapsed,
                                            "answer_id": answer_id,
                                            "amended_answer_text": answer_text if answer_text != raw_transcription else None,
                                        },
                                    )

                                await _send(websocket, {
                                    "type": "status",
                                    "message": "AI is thinking...",
                                    "state": "thinking"
                                }, ws_lock)

                                # ── Invoke LangGraph Planner ──────────────────
                                logger.info("[Voice] Invoking LangGraph planner...")
                                t_llm = time.time()
                                active_spoken_answer_text = answer_text
                                active_spoken_retry_base_state = turn_base_state
                                websocket.interrupted = False
                                live_response = LiveResponse(websocket, ws_lock, mark_speaking) if not dsa_live_instruction else None
                                if live_response and last_voiced_at:
                                    latency_origins[live_response.id] = last_voiced_at
                                while planner_turn_busy:
                                    await asyncio.sleep(0.02)
                                planner_turn_busy = True
                                try:
                                    async with planner_graph_lock:
                                        graph_result = await asyncio.wait_for(
                                            asyncio.to_thread(
                                                invoke_interview_graph,
                                                graph_input,
                                                graph_config,
                                                trace_metadata=graph_trace_metadata(graph_phase),
                                                on_response_delta=live_response.feed if live_response else None,
                                            ),
                                            timeout=45.0,
                                        )
                                except asyncio.TimeoutError:
                                    logger.error("[Voice] LangGraph timed out after 45s.")
                                    if live_response:
                                        live_response.cancel()
                                    graph_result = None

                                llm_elapsed = round(time.time() - t_llm, 2)
                                if session_closing.is_set() or websocket.stale():
                                    raise TurnSuperseded()

                                if graph_result:
                                    planner_action = str(graph_result.get("planner_action") or "speak")
                                    ai_response = str(graph_result.get("planner_response") or "")
                                    if not ai_response and planner_action != "silent":
                                        ai_response = graph_result["messages"][-1]["content"]
                                    interview_ended = graph_result.get("is_complete", False)
                                    if dsa_phase in {"pre_coding", "coding", "post_submit"}:
                                        interview_ended = False
                                    route = graph_result.get("route", "unknown")
                                    topics = question_file.get("topics", [])
                                    topic_index = graph_result.get("current_topic_index", 0) or 0
                                    active_topic = topics[topic_index] if topic_index < len(topics) else {}
                                    topic_key = active_topic.get("round_key") or active_topic.get("topic") or str(topic_index)
                                    active_topic_requires_dsa = (
                                        active_topic.get("dsa_workspace_required")
                                        or active_topic.get("round_type") in {"dsa", "leetcode"}
                                        or active_topic.get("round_mode") == "leetcode"
                                    )
                                    if active_topic_requires_dsa and not dsa_mode_active and topic_key not in dsa_switch_sent_topics:
                                        await prepare_dsa_segment("round_requires_dsa", active_topic)
                                        await emit_mode_switch("round_requires_dsa", active_topic)
                                        dsa_switch_sent_topics.add(topic_key)
                                    logger.info(
                                        f"[Voice] Turn complete ({llm_elapsed}s) | route={route} | "
                                        f"score={graph_result.get('current_topic_score', '?')} | "
                                        f"topic_idx={graph_result.get('current_topic_index')} | "
                                        f"topic_turn={graph_result.get('current_topic_turn')} | "
                                        f"response='{ai_response[:80]}...'"
                                    )
                                else:
                                    planner_action = "speak"
                                    ai_response = "I'm sorry, I took too long to process that. Could you repeat your answer?"
                                    interview_ended = False
                                    logger.warning("[Voice] Using fallback response due to timeout.")

                                if graph_result:
                                    final_graph_state = graph_result
                                    accepted_graph_state = graph_result
                                    dsa_helper_context = graph_result.get("dsa_helper_context") or dsa_helper_context
                                    completed_summary = None
                                    if graph_result.get("route") in {"next_topic", "end"}:
                                        summaries = graph_result.get("round_summaries") or []
                                        completed_summary = summaries[-1] if summaries else None
                                    schedule_runtime_checkpoint("graph_turn_completed", completed_summary)

                                if graph_result and dsa_phase in {"pre_coding", "coding", "post_submit"} and interview_session_id:
                                    log_event(
                                        session_id=interview_session_id,
                                        event_type="dsa_planner_decision",
                                        actor="system",
                                        payload={
                                            "trigger": "candidate_turn",
                                            "action": planner_action,
                                            "code_revision": latest_code_snapshot.get("revision", ""),
                                            "decision": graph_result.get("planner_decision") or {},
                                            "tool_result": (graph_result.get("dsa_helper_context") or {}).get("latest_planner_tool_result") or {},
                                        },
                                    )

                                if planner_action == "silent":
                                    logger.info("[Voice] Planner chose silence for DSA candidate turn.")
                                    schedule_turn_observation(
                                        raw_transcription,
                                        "",
                                        {"planner_action": "silent", "dsa_mode_active": dsa_mode_active},
                                    )
                                    await maybe_open_dsa_workspace_after_prep(graph_result.get("planner_decision") or {})
                                    await _send(
                                        websocket,
                                        {"type": "status", "message": "Listening while you work...", "state": "listening"},
                                        ws_lock,
                                    )
                                    planner_turn_busy = False
                                    continue

                                # Guard against None/empty response
                                if not ai_response or not ai_response.strip():
                                    logger.warning("[Voice] AI response was empty, using fallback.")
                                    ai_response = "Thank you for sharing that. Could you tell me more about your technical background?"

                                if await drain_pending_interrupts():
                                    logger.info("[Voice] Skipping stale AI response after candidate barge-in during thinking.")
                                    pending_answer_prefix = answer_text
                                    pending_retry_base_state = turn_base_state
                                    final_graph_state = turn_base_state or final_graph_state
                                    accepted_graph_state = turn_base_state or accepted_graph_state
                                    if interview_session_id:
                                        log_event(
                                            session_id=interview_session_id,
                                            event_type="candidate_barge_in_during_thinking",
                                            actor="candidate",
                                            payload={
                                                "skipped_ai_response": ai_response[:400],
                                                "will_amend_previous_answer": True,
                                            },
                                        )
                                    planner_turn_busy = False
                                    continue

                                if graph_result and graph_result.get("route") == "next_topic":
                                    await _send(
                                        websocket,
                                        {
                                            "type": "round_transition",
                                            "current_round_index": int(graph_result.get("current_topic_index", 0) or 0),
                                        },
                                        ws_lock,
                                    )
                                if not live_response or live_response.cancelled:
                                    await _send_streamed_text(websocket, role="ai", text=ai_response, lock=ws_lock)
                                if dsa_phase in {"pre_coding", "coding", "post_submit"}:
                                    last_planner_spoke_at = time.time()
                                await append_interview_memory_event(
                                    "ai",
                                    ai_response,
                                    {
                                        "llm_seconds": llm_elapsed,
                                        "route": graph_result.get("route", "unknown") if graph_result else "fallback",
                                    },
                                )
                                if interview_session_id:
                                    log_event(
                                        session_id=interview_session_id,
                                        event_type="ai_text",
                                        actor="ai",
                                        payload={"text": ai_response, "llm_seconds": llm_elapsed},
                                    )
                                    schedule_turn_observation(
                                        transcription.strip(),
                                        ai_response,
                                        {
                                            "route": graph_result.get("route", "unknown") if graph_result else "fallback",
                                            "topic_index": graph_result.get("current_topic_index") if graph_result else None,
                                            "topic_turn": graph_result.get("current_topic_turn") if graph_result else None,
                                            "dsa_mode_active": dsa_mode_active,
                                        },
                                    )

                                # Gate mic before sending audio
                                ai_is_speaking = True
                                ai_speak_start_time = time.time()
                                ai_speak_expected_duration = len(ai_response) / 10.0 + 5.0
                                active_spoken_answer_text = answer_text
                                active_spoken_retry_base_state = turn_base_state
                                success = await live_response.finish(ai_response) if live_response and not live_response.cancelled else await self._speak_and_send(websocket, ai_response, ws_lock)
                                # Playback can finish/fail before private model analysis
                                # and synthesis return. Never re-gate an already ACKed reply.
                                if websocket.playback_done.is_set():
                                    ai_is_speaking = False
                                    active_spoken_answer_text = ""
                                    active_spoken_retry_base_state = None
                                if live_response and interview_session_id:
                                    log_event(session_id=interview_session_id, event_type="turn_latency", actor="system", payload={
                                        "response_id": live_response.id, "stt_ms": round(stt_elapsed * 1000),
                                        "first_text_ms": live_response.first_text_ms, "first_audio_ms": live_response.first_audio_ms,
                                        "model_ms": round(llm_elapsed * 1000), "endpoint_frames": SILENCE_THRESHOLD,
                                        "utterance_end_to_first_audio_ms": round((live_response.started_at - t_utterance_end) * 1000 + live_response.first_audio_ms) if live_response.first_audio_ms is not None else None,
                                    })
                                if not success:
                                    logger.warning("[Voice] TTS failed, immediately ungating microphone.")
                                    ai_is_speaking = False
                                    active_spoken_answer_text = ""
                                    active_spoken_retry_base_state = None
                                    await _send(websocket, {
                                        "type": "status",
                                        "message": "Audio unavailable. Read the question in the transcript, then answer when ready.",
                                        "state": "listening"
                                    }, ws_lock)
                                planner_turn_busy = False

                                await maybe_open_dsa_workspace_after_prep(graph_result.get("planner_decision") or {} if graph_result else {})

                                if dsa_phase == "post_submit":
                                    current_index = int((graph_result or final_graph_state or {}).get("current_topic_index", 0) or 0)
                                    next_dsa_action, ordered_next_index = await decide_dsa_continuation(current_index)
                                    continue_ordered_flow = ordered_next_index is not None
                                    if interview_session_id:
                                        completion_payload = await asyncio.to_thread(
                                            dsa_session_service.complete_segment,
                                            session_id=interview_session_id,
                                            next_action=next_dsa_action,
                                        )
                                        log_event(
                                            session_id=interview_session_id,
                                            event_type="dsa_post_submit_discussion_complete",
                                            actor="system",
                                            payload={
                                                "followup_kind": dsa_post_submit_review.get("followup_kind"),
                                                "needs_optimization_discussion": dsa_post_submit_review.get("needs_optimization_discussion"),
                                            },
                                        )
                                    else:
                                        completion_payload = {"next_action": "end_interview", "message": "DSA segment complete."}
                                    await _send(websocket, {"type": "dsa_segment_complete", **completion_payload}, ws_lock)
                                    dsa_phase = "complete"
                                    dsa_mode_active = False
                                    if next_dsa_action == "continue_normal":
                                        interview_phase = "normal"
                                        ordered_next_index, _ = stage_next_round_after_dsa()
                                        hybrid_resume_pending = False
                                        hybrid_resume_topic_index = None
                                        await _send(
                                            websocket,
                                            {
                                                "type": "status",
                                                "message": "DSA is complete. Continue with the next interview topic.",
                                                "state": "listening",
                                            },
                                            ws_lock,
                                        )
                                        if ordered_next_index is not None:
                                            await announce_next_round(ordered_next_index)
                                    else:
                                        interview_phase = "complete"
                                        await close_dsa_speech()
                                        await _send(
                                            websocket,
                                            {
                                                "type": "interview_complete",
                                                "message": "Interview complete. Your report is being prepared.",
                                            },
                                            ws_lock,
                                        )
                                        break

                                if interview_ended:
                                    logger.info("[Voice] Interview complete (route=end). Closing session.")
                                    await websocket.wait_playback()
                                    await _send(websocket, {
                                        "type": "interview_complete",
                                        "message": "Interview complete! Thank you for participating."
                                    }, ws_lock)
                                    break  # Exit the main message loop

                            except TurnSuperseded:
                                planner_turn_busy = False
                                if live_response:
                                    live_response.cancel()
                                if session_closing.is_set(): break
                                # The inbox retained the candidate's new audio and the
                                # interrupt callback retained the pre-turn state for retry.
                                continue
                            except asyncio.CancelledError:
                                raise  # Let CancelledError propagate (session shutdown)
                            except Exception as turn_error:
                                planner_turn_busy = False
                                if live_response:
                                    live_response.cancel()
                                logger.error(f"[Voice] Per-turn error: {type(turn_error).__name__}: {turn_error}", exc_info=True)
                                # Recover gracefully: notify the user and resume listening
                                try:
                                    if live_response:
                                        await _send(websocket, {"type": "clear", "response_id": live_response.id}, ws_lock)
                                        # A failed graph may have checkpointed the input
                                        # already. Retry from accepted pre-turn history,
                                        # not that partial thread, to avoid duplicate answers.
                                        branch_graph_thread_for_retry()
                                        await asyncio.to_thread(seed_interview_graph, turn_base_state or {}, graph_config)
                                    recovery_msg = "I encountered a brief technical issue. Let's continue -- could you please repeat or rephrase your last answer?"
                                    ai_is_speaking = True
                                    ai_speak_start_time = time.time()
                                    ai_speak_expected_duration = len(recovery_msg) / 10.0 + 5.0
                                    await _send_streamed_text(websocket, role="ai", text=recovery_msg, lock=ws_lock)
                                    success = await self._speak_and_send(websocket, recovery_msg, ws_lock)
                                    if not success:
                                        ai_is_speaking = False
                                except TurnSuperseded:
                                    continue
                                except Exception:
                                    # If even the recovery fails, just reset state and keep listening
                                    ai_is_speaking = False
                                    await _send(websocket, {
                                        "type": "status",
                                        "message": "Technical issue. Please speak again.",
                                        "state": "listening"
                                    }, ws_lock)

        except WebSocketDisconnect:
            logger.info("[Voice] WebSocket disconnected by client.")
        except RuntimeError as e:
            # Starlette raises RuntimeError when receiving after disconnect
            if "disconnect" in str(e).lower():
                logger.info("[Voice] WebSocket disconnected (RuntimeError).")
            else:
                logger.error(f"[Voice] Session RuntimeError: {e}")
        except Exception as e:
            logger.error(f"[Voice] Session error: {type(e).__name__}: {e}", exc_info=True)
        finally:
            session_closing.set()
            if deadline_task:
                deadline_task.cancel()
                await asyncio.gather(deadline_task, return_exceptions=True)
            if closing_audio_task:
                closing_audio_task.cancel()
                await asyncio.gather(closing_audio_task, return_exceptions=True)
            if recognizer: await recognizer.close()
            await websocket.close()
            if partial_review_task:
                partial_review_task.cancel()
                await asyncio.gather(partial_review_task, return_exceptions=True)
            planner_turn_busy = False
            # Stop the keepalive heartbeat
            stop_keepalive.set()
            if keepalive_task:
                keepalive_task.cancel()
                try:
                    await keepalive_task
                except asyncio.CancelledError:
                    pass
            if dsa_prep_auto_open_task and not dsa_prep_auto_open_task.done():
                dsa_prep_auto_open_task.cancel()
                try:
                    await dsa_prep_auto_open_task
                except asyncio.CancelledError:
                    pass
            if dsa_observer_tasks:
                await asyncio.gather(*list(dsa_observer_tasks), return_exceptions=True)
            if insight_buffer_task:
                insight_buffer_task.cancel()
                try:
                    await insight_buffer_task
                except asyncio.CancelledError:
                    pass
            try:
                await flush_insight_buffer("session_final_flush", wait=True)
            except Exception as exc:
                logger.debug("[Voice] Final insight buffer flush skipped: %s", exc)
            if insight_flush_tasks:
                await asyncio.gather(*list(insight_flush_tasks), return_exceptions=True)
            if persistence_tasks:
                await asyncio.gather(*list(persistence_tasks), return_exceptions=True)

            # Determine message count for evaluation
            msg_count = 0
            eval_notes = []
            if final_graph_state:
                eval_notes = final_graph_state.get("evaluation_notes", [])
                msg_count = len(final_graph_state.get("messages", []))
            logger.info(f"[Voice] Session ended | messages={msg_count} | eval_notes={len(eval_notes)}")

            if interview_session_id:
                log_event(
                    session_id=interview_session_id,
                    event_type="websocket_closed_report_pending",
                    actor="system",
                    payload={
                        "message_count": msg_count,
                        "eval_notes": len(eval_notes),
                        # Persist the actual live grader evidence. The finalizer
                        # runs in a separate HTTP request and cannot read the
                        # in-memory LangGraph state after the socket closes.
                        "evaluation_notes": eval_notes,
                        "interview_preferences": interview_preferences,
                        "delivery_observations": delivery_observations,
                        "topic_coverage": (final_graph_state or {}).get("topic_coverage") or {},
                        "interview_brief": question_file.get("interview_brief") or {},
                        "conversation_ledger": (final_graph_state or {}).get("conversation_ledger") or {},
                        "time_budget": budget.snapshot(),
                        "message": "Report generation is owned by the finalize endpoint.",
                    },
                )
            if event_writer_task:
                await event_write_queue.join()
                event_writer_task.cancel()
                try:
                    await event_writer_task
                except asyncio.CancelledError:
                    pass

    def _transcribe(self, audio_bytes: bytes) -> str:
        """Convert raw PCM bytes -> WAV -> Whisper transcription."""
        try:
            wav_io = io.BytesIO()
            with wave.open(wav_io, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)   # 16-bit
                wf.setframerate(16000)
                wf.writeframes(audio_bytes)
            wav_io.seek(0)

            # vad_filter=True uses Whisper's built-in speech activity detection
            # to skip silent/noise-only segments before attempting transcription
            segments, _ = whisper_model.transcribe(
                wav_io,
                beam_size=1,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 700}
            )
            return " ".join(seg.text for seg in segments).strip()
        except Exception as e:
            logger.error(f"[Voice] Transcription error: {e}")
            return ""

    async def _speak_and_send(self, websocket: WebSocket, text: str, lock: Optional[asyncio.Lock] = None) -> bool:
        if isinstance(websocket, SessionTransport):
            response = LiveResponse(websocket, lock or asyncio.Lock(), emit_text=False)
            return await response.finish(text)
        """
        Generate TTS audio, collect ALL chunks, send as ONE payload.
        The 'speaking_done' signal is embedded in the audio message so
        the client knows when to signal 'audio_done' back after playback.
        """
        try:
            await _send(websocket, {
                "type": "status",
                "message": "AI is preparing to speak...",
                "state": "speaking"
            }, lock)
            logger.debug(f"[Voice] Generating TTS for: '{text[:60]}...'")

            communicate = edge_tts.Communicate(text, "en-US-ChristopherNeural")
            full_audio = bytearray()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    full_audio.extend(chunk["data"])

            if full_audio:
                b64 = base64.b64encode(full_audio).decode("utf-8")
                await _send(websocket, {"type": "audio", "data": b64}, lock)
                logger.info(f"[Voice] Audio sent: {len(full_audio)} bytes")
                return True
            else:
                logger.warning("[Voice] Warning: TTS produced no audio. Sending speaking_done anyway.")
                await _send(websocket, {"type": "speaking_done"}, lock)
                return False

        except asyncio.CancelledError:
            logger.info("[Voice] TTS cancelled (barge-in).")
            await _send(websocket, {"type": "speaking_done"}, lock)
            raise
        except Exception as e:
            logger.error(f"[Voice] TTS error: {e}")
            # Even on error, ungate the microphone
            await _send(websocket, {"type": "speaking_done"}, lock)
            return False


manager = VoiceConnectionManager()


async def handle_voice_session(
    websocket: WebSocket,
    job_details: dict,
    candidate_details: dict,
    resume_profile: dict,
    question_file: dict,
    mode_config: Optional[dict] = None,
    interview_session_id: Optional[int] = None,
    resume_review: Optional[dict] = None,
    candidate_memory: Optional[dict] = None,
    opening_audio: Optional[str] = None,
    closing_audio: Optional[str] = None,
    runtime_owner: Optional[dict] = None,
):
    """Entry point called from main.py WebSocket handler."""
    await manager.handle_session(
        websocket,
        job_details,
        candidate_details,
        resume_profile,
        question_file,
        mode_config=mode_config,
        interview_session_id=interview_session_id,
        resume_review=resume_review,
        candidate_memory=candidate_memory,
        opening_audio=opening_audio,
        closing_audio=closing_audio,
        runtime_owner=runtime_owner,
    )
