"""Short-lived response caching for safe Community reads.

The browser remains the first cache for navigation.  This module provides a
small process-local hot cache plus an optional Upstash Redis layer for the
shared Community catalog and ordinary public-community first page.  It never
caches Circle workspaces, because their member and invitation visibility can
change at any time.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from backend.services.cache_service import cache_service


COMMUNITY_CATALOG_TTL_SECONDS = 120
COMMUNITY_DETAIL_TTL_SECONDS = 45
SHARED_CACHE_READ_TIMEOUT_SECONDS = 0.25
SHARED_CACHE_WRITE_TIMEOUT_SECONDS = 0.75


@dataclass
class _HotEntry:
    value: dict[str, Any]
    expires_at: float


_lock = threading.RLock()
_hot_entries: dict[str, _HotEntry] = {}
# A single worker preserves write/delete ordering: an invalidation queued after
# an older write cannot be overtaken by it in Redis.
_shared_cache_writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="community-cache")
_invalidated_keys: set[str] = set()


def community_catalog_cache_key(candidate_id: int) -> str:
    """A candidate-scoped key because membership state is personalized."""
    return cache_service.key("candidate", candidate_id, "community", "catalog")


def community_detail_cache_key(candidate_id: int, slug: str) -> str:
    """Only the unfiltered first page is cached by the server."""
    return cache_service.key("candidate", candidate_id, "community", "detail", slug)


def get_cached_response(key: str) -> dict[str, Any] | None:
    """Read the hot cache first, then fall back to the optional Redis cache."""
    now = time.monotonic()
    with _lock:
        entry = _hot_entries.get(key)
        if entry and entry.expires_at > now:
            return entry.value
        if entry:
            _hot_entries.pop(key, None)
        # A write action may race with an earlier async Redis write. Until the
        # source path stores a fresh value, do not revive that stale remote
        # entry for the current API process.
        if key in _invalidated_keys:
            return None

    cached = cache_service.get_json(key, timeout_seconds=SHARED_CACHE_READ_TIMEOUT_SECONDS)
    if not isinstance(cached, dict):
        return None
    # Redis applies the authoritative expiry. Keep a bounded local hot copy so
    # repeat clicks do not pay an HTTP request to Redis on this API instance.
    with _lock:
        _hot_entries[key] = _HotEntry(value=cached, expires_at=now + 30)
    return cached


def store_cached_response(key: str, value: dict[str, Any], ttl_seconds: int) -> None:
    now = time.monotonic()
    with _lock:
        _hot_entries[key] = _HotEntry(value=value, expires_at=now + min(30, ttl_seconds))
        _invalidated_keys.discard(key)
    # Redis warms after the response path: a slow cache write must never make a
    # first Community visit slower than fetching source data.
    if cache_service.enabled:
        _shared_cache_writer.submit(
            cache_service.set_json,
            key,
            value,
            ttl_seconds,
            timeout_seconds=SHARED_CACHE_WRITE_TIMEOUT_SECONDS,
        )


def invalidate_cached_responses(*keys: str) -> None:
    unique_keys = {key for key in keys if key}
    with _lock:
        for key in unique_keys:
            _hot_entries.pop(key, None)
            _invalidated_keys.add(key)
    if unique_keys and cache_service.enabled:
        # The same serial queue as writes keeps a delayed stale SET ahead of
        # this DEL, never after it; the HTTP response is not held for Redis.
        _shared_cache_writer.submit(
            cache_service._pipeline,
            [["DEL", key] for key in unique_keys],
            timeout_seconds=SHARED_CACHE_READ_TIMEOUT_SECONDS,
        )
