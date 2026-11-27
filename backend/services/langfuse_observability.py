from __future__ import annotations

import contextlib
import logging
from typing import Any, Iterator

from backend.services.llm_client import LANGFUSE_CAPTURE_LLM_IO, _get_langfuse_client

logger = logging.getLogger("interviewer.langfuse")


def should_capture_langfuse_io() -> bool:
    return LANGFUSE_CAPTURE_LLM_IO


@contextlib.contextmanager
def langfuse_observation(
    name: str,
    *,
    as_type: str = "span",
    input: Any | None = None,
    metadata: dict[str, Any] | None = None,
    tags: list[str] | None = None,
    user_id: str | None = None,
    session_id: str | None = None,
    trace_name: str | None = None,
) -> Iterator[Any | None]:
    client = _get_langfuse_client()
    if not client:
        yield None
        return

    try:
        from langfuse import propagate_attributes

        attribute_kwargs: dict[str, Any] = {}
        if trace_name:
            attribute_kwargs["trace_name"] = trace_name
        if user_id:
            attribute_kwargs["user_id"] = user_id
        if session_id:
            attribute_kwargs["session_id"] = session_id
        if tags:
            attribute_kwargs["tags"] = tags
        if metadata:
            attribute_kwargs["metadata"] = metadata
        attributes_context = propagate_attributes(**attribute_kwargs)
        observation_context = client.start_as_current_observation(
            as_type=as_type,
            name=name,
            input=input,
            metadata=metadata,
        )
    except Exception as exc:
        logger.warning("[Langfuse] Could not start span %s: %s", name, str(exc)[:160])
        yield None
        return

    body_failed = False
    try:
        with attributes_context:
            with observation_context as span:
                try:
                    yield span
                except Exception as exc:
                    body_failed = True
                    update_langfuse_observation(
                        span,
                        level="ERROR",
                        status_message=str(exc)[:500],
                    )
                    raise
    except Exception as exc:
        if body_failed:
            raise
        logger.warning("[Langfuse] Span export failed for %s: %s", name, str(exc)[:160])


@contextlib.contextmanager
def langfuse_span(name: str, **kwargs: Any) -> Iterator[Any | None]:
    """Backward-compatible span helper for existing graph instrumentation."""
    with langfuse_observation(name, as_type="span", **kwargs) as observation:
        yield observation


def update_langfuse_observation(observation: Any | None, **kwargs: Any) -> None:
    if not observation:
        return
    try:
        observation.update(**kwargs)
    except Exception as exc:
        logger.warning("[Langfuse] Observation update failed: %s", str(exc)[:160])
