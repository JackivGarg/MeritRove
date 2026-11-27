import asyncio
import json
import unittest
from unittest.mock import patch

from backend.services.interview_transport import LiveResponse, SessionTransport, TurnSuperseded, send_epoch


class Socket:
    def __init__(self):
        self.incoming = asyncio.Queue()
        self.sent = []

    async def receive(self):
        return await self.incoming.get()

    async def send_text(self, raw):
        self.sent.append(json.loads(raw))


class TTS:
    def __init__(self, text, voice):
        self.text = text

    async def stream(self):
        yield {"type": "audio", "data": self.text.encode()}


class InterviewTransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.socket = Socket()
        self.interrupts, self.done = [], []
        async def interrupt(): self.interrupts.append(True)
        async def done(): self.done.append(True)
        self.transport = SessionTransport(self.socket, interrupt, done)
        self.transport.start()
        self.lock = asyncio.Lock()

    async def asyncTearDown(self):
        await self.transport.close()
        send_epoch.set(None)

    @patch("backend.services.interview_transport.edge_tts.Communicate", TTS)
    async def test_first_sentence_audio_before_full_response_and_ordered_metadata(self):
        response = LiveResponse(self.transport, self.lock)
        response.feed("Let's discuss the tradeoff. ")
        for _ in range(20):
            await asyncio.sleep(0)
            if any(p["type"] == "audio" for p in self.socket.sent): break
        self.assertTrue(any(p["type"] == "audio" for p in self.socket.sent))
        self.assertFalse(any(p["type"] == "audio_end" for p in self.socket.sent))
        await response.finish("Let's discuss the tradeoff. What did you measure?")
        audio = [p for p in self.socket.sent if p["type"] == "audio"]
        self.assertEqual([p["sequence"] for p in audio], [0, 1])
        self.assertTrue(all(p["response_id"] == response.id for p in audio))
        text = "".join(p["text"] for p in self.socket.sent if p["type"] == "text_delta")
        self.assertEqual(text, "Let's discuss the tradeoff. What did you measure?")

    @patch("backend.services.interview_transport.edge_tts.Communicate", TTS)
    async def test_legacy_tts_does_not_duplicate_transcript(self):
        response = LiveResponse(self.transport, self.lock, emit_text=False)
        await response.finish("What did you measure?")
        self.assertFalse(any(p["type"] == "text_stream_start" for p in self.socket.sent))
        self.assertTrue(any(p["type"] == "audio_end" for p in self.socket.sent))

    async def test_receiver_handles_interrupt_and_ack_while_turn_is_busy(self):
        response = LiveResponse(self.transport, self.lock)
        await self.socket.incoming.put({"text": json.dumps({"type": "interrupt"})})
        await self.socket.incoming.put({"text": json.dumps({"type": "mode_switch_ack"})})
        await asyncio.wait_for(self.transport.mode_ack.wait(), 1)
        self.assertEqual(self.interrupts, [True])
        self.assertTrue(response.cancelled)
        with self.assertRaises(TurnSuperseded):
            response.feed("Stale speech")
        with self.assertRaises(TurnSuperseded):
            await response.finish("Stale speech")

    async def test_interrupted_audio_is_not_discarded_by_a_drain_reader(self):
        await self.socket.incoming.put({"text": '{"type":"interrupt"}'})
        await self.socket.incoming.put({"bytes": b"candidate audio"})
        await self.socket.incoming.put({"text": '{"type":"code_snapshot","code":"new"}'})
        first = await asyncio.wait_for(self.transport.receive(), 1)
        second = await asyncio.wait_for(self.transport.receive(), 1)
        self.assertEqual(first["bytes"], b"candidate audio")
        self.assertIn("code_snapshot", second["text"])

    async def test_old_audio_ack_cannot_ungate_new_reply(self):
        old = self.transport.response_id()
        new = self.transport.response_id()
        await self.socket.incoming.put({"text": json.dumps({"type": "audio_done", "response_id": old})})
        await asyncio.sleep(0)
        self.assertFalse(self.transport.playback_done.is_set())
        await self.socket.incoming.put({"text": json.dumps({"type": "audio_done", "response_id": new})})
        await asyncio.wait_for(self.transport.playback_done.wait(), 1)
        self.assertEqual(self.done, [True])

    async def test_sender_epoch_suppresses_obsolete_output(self):
        self.transport.epoch += 1
        with self.assertRaises(TurnSuperseded):
            await self.transport.send_text('{"type":"audio","data":"old"}')
        self.assertEqual(self.socket.sent, [])

    async def test_receiver_failure_cancels_inflight_speech(self):
        class FailedSocket(Socket):
            async def receive(self):
                raise RuntimeError("connection lost")
        async def ignore(): pass
        transport = SessionTransport(FailedSocket(), ignore, ignore)
        transport.start()
        response = LiveResponse(transport, self.lock)
        try:
            await asyncio.sleep(0)
            self.assertTrue(response.cancelled)
            with self.assertRaises(TurnSuperseded):
                await response.finish("An obsolete question.")
        finally:
            await transport.close()


if __name__ == "__main__":
    unittest.main()
