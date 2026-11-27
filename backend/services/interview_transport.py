"""Single-reader WebSocket inbox and cancellable, ordered sentence speech."""
from __future__ import annotations

import asyncio
import base64
import json
import re
import time
from contextvars import ContextVar
from typing import Callable
from backend.services.interview_speech import ElevenSpeechSession

import edge_tts

send_epoch: ContextVar[int | None] = ContextVar("interview_send_epoch", default=None)
SENTENCE_FLUSH = object()


class TurnSuperseded(Exception):
    """A candidate resumed speaking; obsolete output must not reach the socket."""


async def prepare_opening_audio(text: str) -> str | None:
    """Cache AI-generated greeting speech during prep; never candidate audio."""
    try:
        audio = bytearray()
        async with asyncio.timeout(6):
            speech = ElevenSpeechSession()
            if speech.available:
                async def sentences(): yield text
                try:
                    async for data in speech.synthesize("prepared", sentences()): audio.extend(data)
                finally:
                    await speech.close()
            else:
                async for chunk in edge_tts.Communicate(text, "en-US-ChristopherNeural").stream():
                    if chunk["type"] == "audio": audio.extend(chunk["data"])
        return base64.b64encode(audio).decode() if audio else None
    except Exception:
        return None


class SessionTransport:
    """Receive continuously even while STT, model inference or synthesis is busy.

    Controls are handled immediately, while bounded microphone frames remain
    ordered for the turn loop. There is never a second websocket reader.
    """
    def __init__(self, websocket, on_interrupt: Callable, on_audio_done: Callable, *, streaming_audio: bool = False, on_audio_started: Callable | None = None, speech_session=None):
        self.websocket = websocket
        self.on_interrupt, self.on_audio_done = on_interrupt, on_audio_done
        self.queue: asyncio.Queue = asyncio.Queue()
        self.queued_audio = 0
        self.epoch = 0
        self.interrupted = False
        self.mode_ack = asyncio.Event()
        self.playback_done = asyncio.Event()
        self.last_response_id: str | None = None
        self.counter = 0
        self.streaming_audio = streaming_audio
        self.on_audio_started = on_audio_started
        self.playing_ids: set[str] = set()
        self.responses: set[LiveResponse] = set()
        self.task: asyncio.Task | None = None
        self.speech = speech_session or ElevenSpeechSession()
        self.response_started = {}
        self.audio_sink = None

    def start(self):
        self.task = asyncio.create_task(self._pump())
        send_epoch.set(self.epoch)

    def response_id(self) -> str:
        self.counter += 1
        self.last_response_id = f"r{self.epoch}_{self.counter}"
        self.playback_done.clear()
        self.response_started[self.last_response_id] = time.monotonic()
        return self.last_response_id

    def stale(self) -> bool:
        epoch = send_epoch.get()
        return epoch is not None and epoch != self.epoch

    async def send_text(self, raw: str):
        if self.stale():
            raise TurnSuperseded()
        await self.websocket.send_text(raw)

    async def receive(self):
        item = await self.queue.get()
        if "bytes" in item:
            self.queued_audio -= 1
        send_epoch.set(self.epoch)
        if item.get("type") == "websocket.disconnect":
            from fastapi import WebSocketDisconnect
            raise WebSocketDisconnect(item.get("code", 1000))
        return item

    async def _pump(self):
        try:
            while True:
                item = await self.websocket.receive()
                if item.get("type") == "websocket.disconnect":
                    for response in list(self.responses):
                        response.cancel()
                    await self.queue.put(item)
                    return
                data = {}
                if item.get("text"):
                    try:
                        data = json.loads(item["text"])
                    except (ValueError, TypeError):
                        pass
                if not isinstance(data, dict):
                    continue
                kind = data.get("type")
                if kind == "interrupt":
                    self.epoch += 1
                    self.interrupted = True
                    for response in list(self.responses):
                        response.cancel()
                    self.playback_done.set()
                    await self.on_interrupt()
                    continue
                if kind == "mode_switch_ack":
                    self.mode_ack.set()
                if kind == "audio_done":
                    if data.get("response_id") in {None, self.last_response_id}:
                        self.playback_done.set()
                        await self.on_audio_done()
                    continue
                if kind == "audio_started":
                    response_id = data.get("response_id")
                    if response_id == self.last_response_id and response_id not in self.playing_ids:
                        self.playing_ids.add(response_id)
                        if self.on_audio_started:
                            await self.on_audio_started(response_id)
                    continue
                if kind == "pong":
                    continue
                # Bound queued audio to ~65 seconds. Controls must not be lost.
                if "bytes" in item:
                    if self.audio_sink is not None:
                        await self.audio_sink(item["bytes"])
                        continue
                    if self.queued_audio >= 256:
                        continue
                    self.queued_audio += 1
                if self.queue.qsize() > 1024:
                    raise RuntimeError("Control inbox overflow")
                await self.queue.put(item)
        except asyncio.CancelledError:
            raise
        except Exception:
            for response in list(self.responses):
                response.cancel()
            await self.queue.put({"type": "websocket.disconnect", "code": 1006})

    async def wait_playback(self, timeout: float = 30):
        if self.last_response_id:
            try:
                await asyncio.wait_for(self.playback_done.wait(), timeout)
            except asyncio.TimeoutError:
                pass  # Browser failures cannot prevent report finalization forever.

    async def close(self):
        for response in list(self.responses):
            response.cancel()
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        await asyncio.gather(*(r.task for r in list(self.responses)), return_exceptions=True)
        await self.speech.close()


class LiveResponse:
    """Stream text immediately, synthesize complete short sentences in order.

    Each audio segment is a complete playable MP3. No full-response buffering,
    no concurrent playback, and no fake per-word typing delays.
    """
    def __init__(self, transport: SessionTransport, lock: asyncio.Lock, on_speaking: Callable | None = None, *, emit_text: bool = True):
        self.transport, self.lock, self.on_speaking = transport, lock, on_speaking
        self.id = transport.response_id()
        self.epoch = transport.epoch
        self.started_at = time.monotonic()
        self.first_text_ms: float | None = None
        self.first_audio_ms: float | None = None
        self.text, self.pending = "", ""
        self.sequence = 0
        self.chunk_sequence = 0
        self.audio_sent = False
        self.emit_text = emit_text
        self.cancelled = False
        self.queue: asyncio.Queue[str | None] = asyncio.Queue()
        self.sentences: asyncio.Queue[str | None] = asyncio.Queue()
        self.loop = asyncio.get_running_loop()
        self.task = asyncio.create_task(self._run())
        transport.responses.add(self)
        self.task.add_done_callback(lambda _: transport.responses.discard(self))

    def feed(self, delta: str):
        if self.cancelled or self.epoch != self.transport.epoch:
            raise TurnSuperseded()
        self.loop.call_soon_threadsafe(self.queue.put_nowait, delta)

    def cancel(self):
        self.cancelled = True
        self.task.cancel()

    def flush_spoken(self):
        """The validated JSON speech string ended; do not wait for private analysis."""
        if self.cancelled or self.epoch != self.transport.epoch: raise TurnSuperseded()
        self.loop.call_soon_threadsafe(self.queue.put_nowait, SENTENCE_FLUSH)

    async def _send(self, kind: str, **data):
        if self.cancelled or self.epoch != self.transport.epoch:
            raise TurnSuperseded()
        async with self.lock:
            await self.transport.send_text(json.dumps({"type": kind, "response_id": self.id, **data}))

    async def _audio(self):
        if self.transport.streaming_audio and self.transport.speech.available:
            await self._provider_audio()
            return
        while True:
            sentence = await self.sentences.get()
            if sentence is None:
                return
            try:
                audio = bytearray()
                async with asyncio.timeout(12):
                    async for chunk in edge_tts.Communicate(sentence, "en-US-ChristopherNeural").stream():
                        if self.cancelled:
                            raise TurnSuperseded()
                        if chunk["type"] == "audio":
                            audio.extend(chunk["data"])
                            if self.transport.streaming_audio:
                                if not self.audio_sent:
                                    await self._send("audio_start", mime="audio/mpeg")
                                if self.first_audio_ms is None:
                                    self.first_audio_ms = round((time.monotonic() - self.started_at) * 1000)
                                    if self.on_speaking:
                                        self.on_speaking()
                                    await self._send("status", state="speaking", message="Interviewer speaking")
                                await self._send("audio_chunk", data=base64.b64encode(chunk["data"]).decode(), sequence=self.chunk_sequence)
                                self.chunk_sequence += 1
                                self.audio_sent = True
                if audio:
                    if self.first_audio_ms is None:
                        self.first_audio_ms = round((time.monotonic() - self.started_at) * 1000)
                    if self.on_speaking and not self.transport.streaming_audio:
                        self.on_speaking()
                    if not self.transport.streaming_audio:
                        await self._send("status", state="speaking", message="Interviewer speaking")
                        await self._send("audio", data=base64.b64encode(audio).decode(), sequence=self.sequence, segmented=True)
                    self.sequence += 1
                    self.audio_sent = True
            except (TurnSuperseded, asyncio.CancelledError):
                raise
            except Exception:
                # Text remains available. Do not speak guessed or stale content.
                continue

    async def _provider_audio(self):
        texts = []
        ended = False
        async def sentences():
            nonlocal ended
            while True:
                text = await self.sentences.get()
                if text is None:
                    ended = True
                    return
                texts.append(text)
                yield text
        try:
            async for data in self.transport.speech.synthesize(self.id, sentences()):
                if not self.audio_sent:
                    await self._send("audio_start", mime="audio/mpeg")
                    self.first_audio_ms = round((time.monotonic() - self.started_at) * 1000)
                    if self.on_speaking: self.on_speaking()
                    await self._send("status", state="speaking", message="Interviewer speaking")
                await self._send("audio_chunk", data=base64.b64encode(data).decode(), sequence=self.chunk_sequence)
                self.chunk_sequence += 1
                self.audio_sent = True
            self.sequence = len(texts)
        except (TurnSuperseded, asyncio.CancelledError):
            raise
        except Exception:
            await self._send("service_degraded", service="speech", message="Speech service unavailable; transcript remains available.")
            if self.audio_sent:
                return  # Never switch voices/replay a sentence after output began.
            while not ended:
                text = await self.sentences.get()
                if text is None: ended = True
                else: texts.append(text)
            # Safe fallback BEFORE any audio. The existing Edge path owns ordering.
            for text in texts: self.sentences.put_nowait(text)
            self.sentences.put_nowait(None)
            speech = self.transport.speech
            # Do not mutate provider availability for other concurrently retiring responses.
            await self._edge_fallback()

    async def _edge_fallback(self):
        while True:
            sentence = await self.sentences.get()
            if sentence is None: return
            try:
                async with asyncio.timeout(6):
                    async for chunk in edge_tts.Communicate(sentence, "en-US-ChristopherNeural").stream():
                        if chunk["type"] != "audio": continue
                        if not self.audio_sent:
                            await self._send("audio_start", mime="audio/mpeg")
                            self.first_audio_ms = round((time.monotonic() - self.started_at) * 1000)
                            if self.on_speaking: self.on_speaking()
                        await self._send("audio_chunk", data=base64.b64encode(chunk["data"]).decode(), sequence=self.chunk_sequence)
                        self.chunk_sequence += 1
                        self.audio_sent = True
                self.sequence += 1
            except (TurnSuperseded, asyncio.CancelledError): raise
            except Exception: return

    async def _run(self):
        audio_task = asyncio.create_task(self._audio())
        try:
            started = False
            while True:
                delta = await self.queue.get()
                if delta is None:
                    break
                if delta is SENTENCE_FLUSH:
                    if self.pending.strip(): self.sentences.put_nowait(self.pending.strip())
                    self.pending = ""
                    self.queue.task_done()
                    continue
                if not started:
                    self.first_text_ms = round((time.monotonic() - self.started_at) * 1000)
                    if self.emit_text:
                        await self._send("text_stream_start", role="ai", stream_id=self.id)
                    started = True
                self.text += delta
                self.pending += delta
                if self.emit_text:
                    await self._send("text_delta", role="ai", stream_id=self.id, text=delta)
                # Never split at an abbreviation/decimal or in the middle of a word.
                while True:
                    match = re.search(r"[.!?](?:[\"']?)\s+", self.pending)
                    if not match or (match.end() < 18 and "?" not in match.group()):
                        break
                    end = match.end()
                    sentence, self.pending = self.pending[:end], self.pending[end:]
                    if sentence.strip():
                        self.sentences.put_nowait(sentence.strip())
                self.queue.task_done()
            if self.pending.strip():
                self.sentences.put_nowait(self.pending.strip())
            self.sentences.put_nowait(None)
            if started and self.emit_text:
                await self._send("text_stream_end", role="ai", stream_id=self.id)
            await audio_task
            await self._send("audio_end", segments=self.sequence)
            if not self.audio_sent:
                await self._send("speaking_done")
        finally:
            audio_task.cancel()
            await asyncio.gather(audio_task, return_exceptions=True)
            self.transport.responses.discard(self)

    async def finish(self, final_text: str):
        # Callbacks were scheduled from a worker thread; let them enqueue first.
        await asyncio.sleep(0)
        if self.cancelled:
            raise TurnSuperseded()
        drained = asyncio.create_task(self.queue.join())
        try:
            done, _ = await asyncio.wait({drained, self.task}, return_when=asyncio.FIRST_COMPLETED)
            if self.task in done:
                if self.cancelled:
                    raise TurnSuperseded()
                await self.task
        finally:
            drained.cancel()
            await asyncio.gather(drained, return_exceptions=True)
        if final_text.startswith(self.text) and len(final_text) > len(self.text):
            self.feed(final_text[len(self.text):])
            await asyncio.sleep(0)
        self.queue.put_nowait(None)
        try:
            await self.task
        except asyncio.CancelledError:
            if self.cancelled:
                raise TurnSuperseded()
            raise
        return self.audio_sent
