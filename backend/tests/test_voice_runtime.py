import asyncio
import importlib
import json
import unittest
from unittest.mock import patch
import numpy as np

# Import the runtime without downloading a model or opening audio devices.
with patch("faster_whisper.WhisperModel"):
    voice = importlib.import_module("backend.services.voice_handler")


class TTS:
    def __init__(self, text, voice): self.text = text
    async def stream(self): yield {"type": "audio", "data": self.text.encode()}


class VoiceSocket:
    query_params = {"streaming_audio": "true"}
    def __init__(self):
        self.queue = asyncio.Queue()
        self.sent = []
        self.answer_sent = False
        self.completed_before_final_ack = False
        self.final_ack_sent = False
        self.ack_tasks = []
        self.loop = asyncio.get_running_loop()

    async def accept(self): pass
    async def receive(self): return await self.queue.get()

    def answer(self):
        loud = (np.ones(4096, dtype=np.int16) * 8000).tobytes()
        quiet = np.zeros(4096, dtype=np.int16).tobytes()
        for chunk in [loud] * 6 + [quiet] * voice.SILENCE_THRESHOLD:
            self.queue.put_nowait({"bytes": chunk})

    async def send_text(self, raw):
        payload = json.loads(raw)
        self.sent.append(payload)
        if payload["type"] == "audio_end":
            if not self.answer_sent:
                self.answer_sent = True
                await self.queue.put({"text": json.dumps({"type": "audio_done", "response_id": payload["response_id"]})})
                self.answer()
            else:
                async def final_ack():
                    await asyncio.sleep(0.02)
                    self.final_ack_sent = True
                    await self.queue.put({"text": json.dumps({"type": "audio_done", "response_id": payload["response_id"]})})
                self.ack_tasks.append(asyncio.create_task(final_ack()))
        if payload["type"] == "interview_complete":
            self.completed_before_final_ack = not self.final_ack_sent


def greeting(input_state):
    return {**input_state, "messages": [{"role": "model", "content": "Explain your design."}],
            "planner_response": "Explain your design.", "planner_action": "speak"}


class VoiceRuntimeTests(unittest.IsolatedAsyncioTestCase):
    @patch("backend.services.interview_transport.edge_tts.Communicate", TTS)
    async def test_transient_graph_failure_releases_turn_lock_and_recovers(self):
        class RetrySocket(VoiceSocket):
            ends = 0
            async def send_text(self, raw):
                payload = json.loads(raw)
                if payload["type"] == "audio_end":
                    self.ends += 1
                    if self.ends == 2:
                        self.sent.append(payload)
                        await self.queue.put({"text": json.dumps({"type": "audio_done", "response_id": payload["response_id"]})})
                        self.answer()
                        return
                await super().send_text(raw)
        socket = RetrySocket()
        calls = []
        threads = []
        def invoke(state, config, **kwargs):
            calls.append(state)
            threads.append(config["configurable"]["thread_id"])
            if len(calls) == 1: return greeting(state)
            if len(calls) == 2:
                kwargs["on_response_delta"]("Let's examine that decision. ")
                import time
                time.sleep(0.03)
                raise RuntimeError("Transient graph failure")
            return {**state, "messages": [*state["messages"], {"role": "model", "content": "Thank you. That completes the interview."}],
                    "planner_response": "Thank you. That completes the interview.", "planner_action": "speak", "is_complete": True}
        with patch.object(voice, "invoke_interview_graph", side_effect=invoke), \
             patch.object(voice.VoiceConnectionManager, "_transcribe", return_value="I compared alternatives and measured peak latency."):
            await asyncio.wait_for(voice.VoiceConnectionManager().handle_session(socket, {}, {}, {},
                {"mode": "normal", "topics": [{"topic": "APIs"}]}), 5)
        self.assertEqual(len(calls), 3)
        self.assertNotEqual(threads[1], threads[2])
        self.assertTrue(any(p["type"] == "clear" for p in socket.sent))
        text = "".join(p.get("text", "") for p in socket.sent if p["type"] == "text_delta")
        self.assertIn("brief technical issue", text)
        self.assertFalse(socket.completed_before_final_ack)

    @patch("backend.services.interview_transport.edge_tts.Communicate", TTS)
    async def test_early_playback_failure_does_not_regate_the_next_candidate_answer(self):
        import threading
        early_ack = threading.Event()
        class EarlyFailureSocket(VoiceSocket):
            failed_id = None
            async def send_text(self, raw):
                payload = json.loads(raw)
                if payload["type"] == "audio_start" and self.answer_sent and self.failed_id is None:
                    self.failed_id = payload["response_id"]
                    await self.queue.put({"text": json.dumps({"type": "audio_done", "response_id": self.failed_id})})
                    await asyncio.sleep(0.01)
                    early_ack.set()
                if payload["type"] == "audio_end" and payload["response_id"] == self.failed_id:
                    self.sent.append(payload)
                    self.answer()  # No second playback ACK: the browser rejected this response.
                    return
                await super().send_text(raw)
        socket = EarlyFailureSocket()
        calls = []
        def invoke(state, config, **kwargs):
            calls.append(state)
            if len(calls) == 1: return greeting(state)
            if len(calls) == 2:
                kwargs["on_response_delta"]("Which tradeoff mattered most? ")
                self.assertTrue(early_ack.wait(2))
                return {**state, "messages": [*greeting(calls[0])["messages"], *state["messages"],
                    {"role": "model", "content": "Which tradeoff mattered most? "}],
                    "planner_response": "Which tradeoff mattered most? ", "planner_action": "speak", "is_complete": False}
            return {**state, "messages": [*state["messages"], {"role": "model", "content": "Thank you. That completes the interview."}],
                    "planner_response": "Thank you. That completes the interview.", "planner_action": "speak", "is_complete": True}
        with patch.object(voice, "invoke_interview_graph", side_effect=invoke), \
             patch.object(voice.VoiceConnectionManager, "_transcribe", side_effect=["I compared indexing strategies and measured latency.", "I traded write overhead for faster reads."]):
            await asyncio.wait_for(voice.VoiceConnectionManager().handle_session(socket, {}, {}, {},
                {"mode": "normal", "topics": [{"topic": "SQL"}]}), 5)
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[-1]["messages"][-1]["answer_id"], "A2")
        self.assertFalse(socket.completed_before_final_ack)

    @patch("backend.services.interview_transport.edge_tts.Communicate", TTS)
    async def test_company_first_coding_round_waits_for_workspace_before_problem_speech(self):
        class CodingSocket(VoiceSocket):
            acknowledged = False
            async def send_text(self, raw):
                payload = json.loads(raw)
                if payload["type"] == "mode_switch_ack_required":
                    self.acknowledged = True
                    await self.queue.put({"text": '{"type":"mode_switch_ack"}'})
                if payload["type"] == "audio_end" and not self.answer_sent:
                    self.answer_sent = True
                    self.sent.append(payload)
                    await self.queue.put({"text": json.dumps({"type": "audio_done", "response_id": payload["response_id"]})})
                    await self.queue.put({"text": '{"type":"dsa_done"}'})
                    return
                await super().send_text(raw)
        socket = CodingSocket()
        def invoke(state, config, **kwargs):
            self.assertTrue(socket.acknowledged)
            self.assertEqual(state["dsa_phase"], "coding")
            return greeting(state)
        question = {"question_id": "two_sum", "title": "Two Sum", "difficulty": "hard", "description": "Return two indices."}
        completed = {"current_topic_index": 0, "is_complete": True, "planner_response": "Thank you. That completes the interview.",
                     "topic_coverage": {"0": {"status": "answered"}}, "messages": [], "evaluation_notes": []}
        with patch.object(voice, "invoke_interview_graph", side_effect=invoke), \
             patch.object(voice.local_dsa_helper_service, "analyze_question", return_value={}), \
             patch.object(voice, "plan_dsa_handoff", return_value=completed):
            await asyncio.wait_for(voice.VoiceConnectionManager().handle_session(socket, {}, {}, {},
                {"mode": "company", "mode_config": {"interview_type": "company"},
                 "topics": [{"topic": "Coding", "round_type": "dsa"}], "prepared_dsa": {"question": question}}), 5)
        switches = [p for p in socket.sent if p["type"] == "mode_switch"]
        self.assertEqual(switches[0]["duration_minutes"], 15)
        self.assertFalse(socket.completed_before_final_ack)

    @patch("backend.services.interview_transport.edge_tts.Communicate", TTS)
    async def test_complete_voice_turn_waits_for_closing_playback_and_has_no_duplicate_text(self):
        socket = VoiceSocket()
        calls = []
        def invoke(state, config, **kwargs):
            calls.append(state)
            if len(calls) == 1: return greeting(state)
            return {**state, "messages": [*greeting(calls[0])["messages"], *state["messages"],
                {"role": "model", "content": "That completes our interview. Thank you."}],
                "planner_response": "That completes our interview. Thank you.", "planner_action": "speak",
                "is_complete": True, "route": "end", "current_topic_index": 0}
        with patch.object(voice, "invoke_interview_graph", side_effect=invoke), patch.object(voice.VoiceConnectionManager, "_transcribe", return_value="I compared alternatives and measured latency under realistic peak load."):
            await asyncio.wait_for(voice.VoiceConnectionManager().handle_session(socket, {}, {}, {},
                {"mode": "normal", "topics": [{"topic": "APIs"}]}), 5)
        self.assertEqual(len(calls), 2)
        self.assertFalse(socket.completed_before_final_ack)
        starts = [p for p in socket.sent if p["type"] == "text_stream_start"]
        self.assertEqual(len(starts), 2)
        self.assertTrue(any(p["type"] == "audio_chunk" for p in socket.sent))
        self.assertEqual(calls[1]["messages"][-1]["answer_id"], "A1")

    @patch("backend.services.interview_transport.edge_tts.Communicate", TTS)
    async def test_barge_in_amends_answer_in_a_new_thread_and_does_not_emit_stale_reply(self):
        socket = VoiceSocket()
        calls = []
        def invoke(state, config, **kwargs):
            calls.append((state, config))
            if len(calls) == 1: return greeting(state)
            if len(calls) == 2:
                def interrupt_and_continue():
                    socket.queue.put_nowait({"text": '{"type":"interrupt"}'})
                    socket.answer()
                socket.loop.call_soon_threadsafe(interrupt_and_continue)
                # Wait for the inbox to invalidate this response.
                import time
                for _ in range(100):
                    time.sleep(0.001)
                    try: kwargs["on_response_delta"]("")
                    except voice.TurnSuperseded: raise
                raise AssertionError("Interrupt not consumed while model was busy")
            return {**state, "messages": [*state["messages"], {"role": "model", "content": "Thank you. That completes our interview."}],
                "planner_action": "speak", "planner_response": "Thank you. That completes our interview.",
                "route": "end", "is_complete": True, "current_topic_index": 0}
        with patch.object(voice, "invoke_interview_graph", side_effect=invoke), patch.object(voice.VoiceConnectionManager, "_transcribe", side_effect=["I designed idempotent retries for payment requests.", "I also checked duplicate requests in integration tests."]):
            await asyncio.wait_for(voice.VoiceConnectionManager().handle_session(socket, {}, {}, {},
                {"mode": "normal", "topics": [{"topic": "APIs"}]}), 5)
        self.assertEqual(len(calls), 3)
        self.assertNotEqual(calls[1][1]["configurable"]["thread_id"], calls[2][1]["configurable"]["thread_id"])
        answer = calls[2][0]["messages"][-1]
        self.assertIn("idempotent retries", answer["content"])
        self.assertIn("integration tests", answer["content"])
        self.assertEqual(answer["answer_id"], "A1")
        self.assertTrue(any(p["type"] == "clear" for p in socket.sent))
        self.assertFalse(socket.completed_before_final_ack)


if __name__ == "__main__": unittest.main()
