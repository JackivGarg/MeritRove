"""Postgres engine construction shared by current database modules."""

from __future__ import annotations

import time
from urllib.parse import urlparse

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine

from backend.core.config import settings
from backend.services.performance_telemetry import record_sql


def normalize_database_url(url: str) -> str:
    if url.startswith("postgresql+"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    return url


def create_postgres_engine(database_url: str, *, application_name: str) -> Engine:
    """Create a bounded SQLAlchemy pool suitable for the persistent FastAPI app."""
    parsed = urlparse(database_url.replace("postgresql+psycopg://", "postgresql://", 1))
    connect_args: dict[str, object] = {
        "connect_timeout": settings.database_connect_timeout_seconds,
        "application_name": application_name,
    }
    if parsed.port == 6543:
        # Supabase transaction pooler does not support prepared statements.
        connect_args["prepare_threshold"] = None

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_recycle=settings.database_pool_recycle_seconds,
        connect_args=connect_args,
    )
    if settings.performance_telemetry_enabled:
        @event.listens_for(engine, "before_cursor_execute")
        def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            del cursor, statement, parameters, executemany
            conn.info.setdefault("interviewer_query_starts", {})[id(context)] = time.perf_counter()

        @event.listens_for(engine, "after_cursor_execute")
        def _after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            del cursor, statement, parameters, executemany
            started_at = conn.info.setdefault("interviewer_query_starts", {}).pop(id(context), None)
            if started_at is not None:
                record_sql(time.perf_counter() - started_at)
    return engine
