"""Small, opt-in request telemetry without storing application content."""

from __future__ import annotations

import logging
import time
import uuid
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("interviewer.performance")


@dataclass
class PerformanceStats:
    request_id: str
    route: str
    started_at: float = field(default_factory=time.perf_counter)
    sql_count: int = 0
    sql_seconds: float = 0.0
    cache_hits: int = 0
    cache_misses: int = 0
    cache_errors: int = 0
    cache_seconds: float = 0.0


_stats: ContextVar[Optional[PerformanceStats]] = ContextVar("performance_stats", default=None)


def begin_request(route: str) -> Token:
    return _stats.set(PerformanceStats(request_id=uuid.uuid4().hex[:12], route=route))


def end_request(token: Token, *, status_code: int) -> None:
    stats = _stats.get()
    _stats.reset(token)
    if not stats:
        return
    elapsed_ms = (time.perf_counter() - stats.started_at) * 1000
    logger.info(
        "[Performance] route=%s status=%s request_id=%s elapsed_ms=%.1f sql_count=%s sql_ms=%.1f cache_hit=%s cache_miss=%s cache_error=%s cache_ms=%.1f",
        stats.route,
        status_code,
        stats.request_id,
        elapsed_ms,
        stats.sql_count,
        stats.sql_seconds * 1000,
        stats.cache_hits,
        stats.cache_misses,
        stats.cache_errors,
        stats.cache_seconds * 1000,
    )


def record_sql(elapsed_seconds: float) -> None:
    stats = _stats.get()
    if stats:
        stats.sql_count += 1
        stats.sql_seconds += max(0.0, elapsed_seconds)


def record_cache(*, hit: Optional[bool], elapsed_seconds: float, error: bool = False) -> None:
    stats = _stats.get()
    if not stats:
        return
    stats.cache_seconds += max(0.0, elapsed_seconds)
    if error:
        stats.cache_errors += 1
    elif hit:
        stats.cache_hits += 1
    else:
        stats.cache_misses += 1
