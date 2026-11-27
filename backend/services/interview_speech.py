"""Credential-gated streaming speech transports; no audio is written to disk."""
from __future__ import annotations
import asyncio
import base64
import json
import os
from urllib.parse import urlencode, quote

import aiohttp
from backend.services.interview_context_v2 import enabled


class ElevenSpeechSession:
    def __init__(self):
        self.key = os.getenv("ELEVENLABS_API_KEY", "")
        self.available = enabled("INTERVIEW_STREAMING_TTS_ENABLED") and bool(self.key)
        self.http = None
        self.socket = None
        self.reader = None
        self.contexts = {}
        self.lock = asyncio.Lock()

    async def connect(self):
        async with self.lock:
            if self.socket and not self.socket.closed:
                return
            self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=3))
            voice = quote(os.getenv("ELEVENLABS_INTERVIEW_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb"), safe="")
            url = f"wss://api.elevenlabs.io/v1/text-to-speech/{voice}/multi-stream-input?" + urlencode({
                "model_id": "eleven_flash_v2_5", "output_format": "mp3_44100_128", "auto_mode": "true", "inactivity_timeout": 180})
            try:
                self.socket = await self.http.ws_connect(url, headers={"xi-api-key": self.key}, heartbeat=15)
                self.reader = asyncio.create_task(self._read())
            except BaseException:
                await self.http.close()
                self.http = None
                raise

    async def _read(self):
        try:
            async for message in self.socket:
                if message.type != aiohttp.WSMsgType.TEXT:
                    continue
                data = json.loads(message.data)
                ctx = data.get("context_id") or data.get("contextId")
                if data.get("error"):
                    raise RuntimeError("Speech generation unavailable")
                queue = self.contexts.get(ctx)
                if queue is None:
                    continue  # Cancelled contexts can still have in-flight provider frames.
                if data.get("audio"):
                    queue.put_nowait(base64.b64decode(data["audio"], validate=True))
                if data.get("is_final") or data.get("isFinal"):
                    queue.put_nowait(None)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
        finally:
            for queue in self.contexts.values():
                queue.put_nowait(RuntimeError("Speech connection ended"))

    async def synthesize(self, context_id: str, sentences):
        await self.connect()
        queue = asyncio.Queue()
        self.contexts[context_id] = queue
        async def send():
            await self.socket.send_json({"context_id": context_id, "text": " ", "voice_settings": {
                "stability": 0.5, "similarity_boost": 0.75, "use_speaker_boost": False}})
            async for text in sentences:
                await self.socket.send_json({"context_id": context_id, "text": text + " "})
            # Closing flushes the remaining context and yields its final output.
            await self.socket.send_json({"context_id": context_id, "flush": True})
            await self.socket.send_json({"context_id": context_id, "close_context": True})
        sender = asyncio.create_task(send())
        async def forward_error():
            try:
                await sender
            except Exception:
                queue.put_nowait(RuntimeError("Speech input failed"))
        watcher = asyncio.create_task(forward_error())
        try:
            while True:
                item = await asyncio.wait_for(queue.get(), 6)
                if isinstance(item, Exception): raise item
                if item is None: break
                yield item
        finally:
            sender.cancel(); watcher.cancel()
            await asyncio.gather(sender, watcher, return_exceptions=True)
            await self.cancel(context_id)

    async def cancel(self, context_id):
        if self.contexts.pop(context_id, None) is not None and self.socket and not self.socket.closed:
            try:
                await asyncio.wait_for(self.socket.send_json({"context_id": context_id, "close_context": True}), 1)
            except Exception:
                pass

    async def close(self):
        if self.reader: self.reader.cancel()
        if self.socket: await self.socket.close()
        if self.reader: await asyncio.gather(self.reader, return_exceptions=True)
        if self.http: await self.http.close()


class FluxRecognitionSession:
    """One server-side socket per microphone session, no speculative LLM starts."""
    def __init__(self, on_result, on_failure, keyterms=()):
        self.on_result, self.on_failure = on_result, on_failure
        self.key = os.getenv("DEEPGRAM_API_KEY", "")
        self.keyterms = list(dict.fromkeys(str(t) for t in keyterms if t))[:40]
        self.http = self.socket = self.reader = None
        self.seen = set()
        self.closed = False

    async def connect(self):
        params = {"model": "flux-general-en", "encoding": "linear16", "sample_rate": 16000,
            "eot_threshold": "0.8", "eot_timeout_ms": "5000", "mip_opt_out": "true"}
        # Bound by characters too, staying below the provider's 500-token keyterm limit.
        terms, size = [], 0
        for term in self.keyterms:
            if size + len(term) <= 400:
                terms.append(("keyterm", term)); size += len(term)
        url = "wss://api.deepgram.com/v2/listen?" + urlencode([*params.items(), *terms])
        self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=3))
        try:
            self.socket = await self.http.ws_connect(url, headers={"Authorization": f"Token {self.key}"}, heartbeat=15)
            self.reader = asyncio.create_task(self._read())
        except BaseException:
            await self.http.close()
            raise

    async def send(self, pcm: bytes):
        await self.socket.send_bytes(pcm)

    async def _read(self):
        try:
            async for message in self.socket:
                if message.type != aiohttp.WSMsgType.TEXT: continue
                data = json.loads(message.data)
                if data.get("type") == "Error": raise RuntimeError("Recognition unavailable")
                if data.get("type") != "TurnInfo": continue
                event, text = data.get("event"), data.get("transcript", "").strip()
                if not text: continue
                final = event == "EndOfTurn"
                identity = data.get("turn_index")
                if final and identity in self.seen: continue
                if final: self.seen.add(identity)
                await self.on_result({"text": text, "final": final, "turn_index": identity,
                    "words": data.get("words") or [], "end_of_turn_confidence": data.get("end_of_turn_confidence")})
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
        finally:
            if not self.closed: await self.on_failure()

    async def close(self):
        self.closed = True
        own_reader = self.reader is asyncio.current_task()
        if self.reader and not own_reader: self.reader.cancel()
        if self.socket: await self.socket.close()
        if self.reader and not own_reader: await asyncio.gather(self.reader, return_exceptions=True)
        if self.http: await self.http.close()
