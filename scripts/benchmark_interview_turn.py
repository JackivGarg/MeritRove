r"""Synthetic provider/TTS smoke test; no mic, candidate records, or database writes.

Run explicitly: venv\Scripts\python.exe -m scripts.benchmark_interview_turn --live
Results exclude microphone endpointing and STT; never call them end-to-end latency.
"""
import argparse
import asyncio
import json
import time
import uuid
import logging
from unittest.mock import patch

from backend.graph.graph import invoke_interview_graph
from backend.services.interview_transport import SessionTransport, LiveResponse
from backend.services.langfuse_observability import langfuse_span
from backend.graph import adaptive_interviewer


class Sink:
    async def send_text(self, raw):
        pass  # Consume audio in memory without writing or playing it.


async def run():
    # Match a candidate's hot turn AFTER the opening initialized tracing.
    with langfuse_span("synthetic-warmup", input={"synthetic": True}):
        pass
    async def ignore(): pass
    transport = SessionTransport(Sink(), ignore, ignore, streaming_audio=True)
    response = LiveResponse(transport, asyncio.Lock())
    state = {"messages": [
        {"role": "model", "content": "How did you keep retries safe in your API?"},
        {"role": "user", "answer_id": "A1", "content": "I added an idempotency key to each payment request. We stored the key and response atomically so retries returned the same result. I used exponential backoff with jitter and checked duplicate payment attempts in integration tests."}],
        "candidate_name": "Synthetic candidate", "resume_profile": {"skills": ["Python", "SQL"]},
        "question_file": {"mode": "normal", "topics": [{"topic": "APIs", "difficulty": "medium"}, {"topic": "SQL", "difficulty": "medium"}]},
        "mode_config": {"interview_type": "normal"}, "current_topic_index": 0, "current_topic_turn": 1,
        "topic_coverage": {"0": {"status": "asked"}}, "verbal_elapsed_seconds": 120}
    start = time.monotonic()
    diagnostic = {"raw_chunks": 0, "first_raw_delta_ms": None}
    original_llm = adaptive_interviewer.call_llm_stream
    def measured_llm(*args, **kwargs):
        callback = kwargs.get("on_delta")
        def measured_delta(delta):
            diagnostic["raw_chunks"] += 1
            if diagnostic["first_raw_delta_ms"] is None:
                diagnostic["first_raw_delta_ms"] = round((time.monotonic() - start) * 1000)
            if callback: callback(delta)
        kwargs["on_delta"] = measured_delta
        raw = original_llm(*args, **kwargs)
        try: diagnostic["key_order"] = list(json.loads(raw))
        except ValueError: pass
        return raw
    try:
        with patch.object(adaptive_interviewer, "call_llm_stream", measured_llm):
            result = await asyncio.to_thread(invoke_interview_graph, state,
                {"configurable": {"thread_id": f"latency-smoke-{uuid.uuid4()}"}}, on_response_delta=response.feed)
        model_ms = round((time.monotonic() - start) * 1000)
        await response.finish(result["planner_response"])
        print(json.dumps({"kind": "synthetic_live_model_and_tts", "model_complete_ms": model_ms,
            "first_text_ms": response.first_text_ms, "first_audio_ms": response.first_audio_ms,
            "audio_segments": response.sequence, "action": result["planner_decision"].get("action"),
            "stream_diagnostic": diagnostic,
            "grounded_evidence": bool((result.get("evaluation_notes") or [{}])[-1].get("evidence_grounded")),
            "response": result["planner_response"], "excludes": ["endpointing", "STT", "browser playback", "real mic conditions"]}, indent=2))
    finally:
        await transport.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use configured providers; may consume API quota")
    if not parser.parse_args().live:
        parser.error("Pass --live to explicitly run the provider smoke test")
    asyncio.run(run())
