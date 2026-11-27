"""Small optional Upstash Redis cache backed by the HTTPS REST API.

Postgres/Supabase remains the source of truth. Every caller must continue
correctly when caching is disabled or Upstash is unavailable.
"""

import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Any, Optional

from backend.services.performance_telemetry import record_cache

logger = logging.getLogger("interviewer.cache")


class CacheService:
    def __init__(self) -> None:
        self.base_url = os.getenv("UPSTASH_REDIS_REST_URL", "").strip().rstrip("/")
        self.token = os.getenv("UPSTASH_REDIS_REST_TOKEN", "").strip()
        self.version = os.getenv("CACHE_VERSION", "1").strip() or "1"
        self.timeout_seconds = float(os.getenv("CACHE_HTTP_TIMEOUT_SECONDS", "1"))

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.token)

    def key(self, *parts: Any) -> str:
        cleaned = [str(part).strip().lower().replace(" ", "_") for part in parts if str(part).strip()]
        return ":".join([f"cache:v{self.version}", *cleaned])

    def _pipeline(self, commands: list[list[Any]], *, timeout_seconds: float | None = None) -> Optional[list[dict[str, Any]]]:
        if not self.enabled:
            return None
        request = urllib.request.Request(
            f"{self.base_url}/pipeline",
            data=json.dumps(commands, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
            method="POST",
        )
        started_at = time.perf_counter()
        timeout = self.timeout_seconds if timeout_seconds is None else max(0.05, float(timeout_seconds))
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            logger.debug("[Cache] Upstash pipeline commands=%s elapsed_ms=%.1f", len(commands), (time.perf_counter() - started_at) * 1000)
            return payload if isinstance(payload, list) else None
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError) as exc:
            logger.warning(
                "[Cache] Upstash request failed after %.1fms; using source path: %s",
                (time.perf_counter() - started_at) * 1000,
                exc,
            )
            return None

    def get_json(self, key: str, *, timeout_seconds: float | None = None) -> Optional[Any]:
        started_at = time.perf_counter()
        result = self._pipeline([["GET", key]], timeout_seconds=timeout_seconds)
        if not result:
            record_cache(hit=False, elapsed_seconds=time.perf_counter() - started_at)
            logger.debug("[Cache] miss key=%s", key)
            return None
        raw = result[0].get("result") if isinstance(result[0], dict) else None
        if raw is None:
            record_cache(hit=False, elapsed_seconds=time.perf_counter() - started_at)
            logger.debug("[Cache] miss key=%s", key)
            return None
        try:
            value = json.loads(raw) if isinstance(raw, str) else raw
            record_cache(hit=True, elapsed_seconds=time.perf_counter() - started_at)
            logger.debug("[Cache] hit key=%s", key)
            return value
        except (TypeError, ValueError) as exc:
            record_cache(hit=None, elapsed_seconds=time.perf_counter() - started_at, error=True)
            logger.warning("[Cache] malformed value key=%s: %s", key, exc)
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int, *, timeout_seconds: float | None = None) -> bool:
        if not self.enabled:
            return False
        try:
            encoded = json.dumps(value, ensure_ascii=False, default=str, separators=(",", ":"))
        except (TypeError, ValueError) as exc:
            logger.warning("[Cache] serialization failed key=%s: %s", key, exc)
            return False
        result = self._pipeline([["SET", key, encoded, "EX", max(1, int(ttl_seconds))]], timeout_seconds=timeout_seconds)
        success = bool(result and isinstance(result[0], dict) and result[0].get("result") == "OK")
        logger.debug("[Cache] %s key=%s", "write" if success else "write failed", key)
        return success

    def delete(self, key: str, *, timeout_seconds: float | None = None) -> bool:
        return bool(self._pipeline([["DEL", key]], timeout_seconds=timeout_seconds))


cache_service = CacheService()
