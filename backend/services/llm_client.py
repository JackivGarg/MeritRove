"""
Shared LLM routing for the interview backend.

Provider split:
- Groq handles the hot path: live interview turns, grading, follow-up questions, and chat.
- Cerebras handles cold, high-value synthesis first: resume review, question prep,
  final evaluation, and behavior summaries.

All public functions keep the old call sites stable.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Iterable, Callable

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

logger = logging.getLogger("interviewer.llm")


@dataclass(frozen=True)
class ModelTarget:
    provider: str
    model: str


@dataclass(frozen=True)
class LLMResult:
    text: str
    usage_details: dict[str, int]
    cost_details: dict[str, float]


GROQ_API_KEY = os.getenv("GROQ_API_KEY")
CEREBRAS_API_KEY = os.getenv("CEREBRAS_API_KEY")
CEREBRAS_BASE_URL = os.getenv("CEREBRAS_BASE_URL", "https://api.cerebras.ai/v1").rstrip("/")
LANGFUSE_ENABLED = os.getenv("LANGFUSE_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"}
LANGFUSE_CAPTURE_LLM_IO = os.getenv("LANGFUSE_CAPTURE_LLM_IO", "false").strip().lower() in {"1", "true", "yes", "on"}


GROQ_ESTIMATED_MODEL_RATES: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.075, 0.30),
    "qwen/qwen3.6-27b": (0.60, 3.00),
}


def _provider_rate(provider: str, model: str, direction: str) -> float:
    """Return an estimated USD cost per one million tokens.

    Groq's published on-demand price is used per model so free-tier traffic
    still produces a realistic deployment estimate. An environment variable
    takes precedence for providers/models with a contract-specific price.
    """
    key = f"LANGFUSE_{provider.upper()}_{direction.upper()}_COST_PER_MILLION_USD"
    configured_rate = os.getenv(key)
    if configured_rate is not None:
        try:
            return max(0.0, float(configured_rate))
        except ValueError:
            logger.warning("[Langfuse] Invalid %s; using the built-in estimate", key)
    if provider == "groq":
        input_rate, output_rate = GROQ_ESTIMATED_MODEL_RATES.get(model.lower(), (0.0, 0.0))
        return input_rate if direction == "input" else output_rate
    try:
        return max(0.0, float(configured_rate or "0"))
    except ValueError:
        return 0.0

_groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# Hot path: frequent websocket turns. Rotate Groq and Cerebras to spread free-tier limits.
GROQ_LIVE_PRIMARY = os.getenv("GROQ_LIVE_PRIMARY_MODEL", "openai/gpt-oss-120b")
GROQ_LIVE_FALLBACK = os.getenv("GROQ_LIVE_FALLBACK_MODEL", "qwen/qwen3.6-27b")
GROQ_LIVE_FINAL = os.getenv("GROQ_LIVE_FINAL_MODEL", "openai/gpt-oss-20b")
CEREBRAS_LIVE_PRIMARY = os.getenv("CEREBRAS_LIVE_PRIMARY_MODEL", "gpt-oss-120b")
CEREBRAS_LIVE_FALLBACK = os.getenv("CEREBRAS_LIVE_FALLBACK_MODEL", "zai-glm-4.7")

# Cold path: fewer calls, higher synthesis value. Try Cerebras first, then Groq.
CEREBRAS_COLD_PRIMARY = os.getenv("CEREBRAS_COLD_PRIMARY_MODEL", "gpt-oss-120b")
CEREBRAS_COLD_FALLBACK = os.getenv("CEREBRAS_COLD_FALLBACK_MODEL", "zai-glm-4.7")
GROQ_COLD_PRIMARY = os.getenv("GROQ_COLD_PRIMARY_MODEL", "openai/gpt-oss-120b")
GROQ_COLD_FALLBACK = os.getenv("GROQ_COLD_FALLBACK_MODEL", "openai/gpt-oss-20b")

# Behavior summaries are cron/after-session work, so quality matters more than sub-second speed.
CEREBRAS_SUMMARY_PRIMARY = os.getenv("CEREBRAS_SUMMARY_PRIMARY_MODEL", "gpt-oss-120b")
GROQ_SUMMARY_PRIMARY = os.getenv("GROQ_SUMMARY_PRIMARY_MODEL", "openai/gpt-oss-20b")
GROQ_SUMMARY_FALLBACK = os.getenv("GROQ_SUMMARY_FALLBACK_MODEL", "openai/gpt-oss-120b")

# Post-interview chat is grounded Q&A. It can spend a little more time than live voice.
GROQ_CHAT_PRIMARY = os.getenv("GROQ_CHAT_PRIMARY_MODEL", "qwen/qwen3.6-27b")
GROQ_CHAT_FALLBACK = os.getenv("GROQ_CHAT_FALLBACK_MODEL", "openai/gpt-oss-20b")
GROQ_CHAT_FINAL = os.getenv("GROQ_CHAT_FINAL_MODEL", "openai/gpt-oss-120b")

_route_counters: dict[str, int] = {}
_disabled_providers: set[str] = set()
_langfuse_client: Any | None = None
_langfuse_unavailable_logged = False


def _extract_usage_details(usage: Any) -> dict[str, int]:
    if not usage:
        return {}

    def get_value(*names: str) -> int | None:
        for name in names:
            value = usage.get(name) if isinstance(usage, dict) else getattr(usage, name, None)
            if value is not None:
                try:
                    return int(value)
                except (TypeError, ValueError):
                    return None
        return None

    details: dict[str, int] = {}
    input_tokens = get_value("prompt_tokens", "input_tokens", "input")
    output_tokens = get_value("completion_tokens", "output_tokens", "output")
    total_tokens = get_value("total_tokens", "total")
    details_object = usage.get("prompt_tokens_details") if isinstance(usage, dict) else getattr(usage, "prompt_tokens_details", None)
    cached_tokens = (
        details_object.get("cached_tokens") if isinstance(details_object, dict) else getattr(details_object, "cached_tokens", None)
    )
    try:
        cached_tokens = max(0, int(cached_tokens or 0))
    except (TypeError, ValueError):
        cached_tokens = 0
    if input_tokens is not None:
        # Langfuse usage buckets must not overlap. Groq's prompt_tokens is
        # inclusive, so cached input is removed from normal input.
        details["input"] = max(0, input_tokens - cached_tokens)
    if cached_tokens:
        details["input_cached"] = cached_tokens
    if output_tokens is not None:
        details["output"] = output_tokens
    if total_tokens is not None:
        details["total"] = total_tokens
    return details


def _cost_details(provider: str, model: str, usage_details: dict[str, int]) -> dict[str, float]:
    """Calculate authoritative cost details from configured provider rates.

    Ingested cost details override Langfuse model-price inference. For Groq we
    use current public on-demand prices as a deployment estimate; local Ollama
    remains $0 unless the operator configures an infrastructure estimate.
    """
    input_rate = _provider_rate(provider, model, "input")
    input_cost = usage_details.get("input", 0) * input_rate / 1_000_000
    # Use the standard published input rate for every input token. This is a
    # stable deployment estimate and deliberately excludes temporary/cache
    # discounts, committed-use discounts, and free-tier promotions.
    cached_input_cost = usage_details.get("input_cached", 0) * input_rate / 1_000_000
    output_cost = usage_details.get("output", 0) * _provider_rate(provider, model, "output") / 1_000_000
    return {
        "input": input_cost,
        "input_cached": cached_input_cost,
        "output": output_cost,
        "total": input_cost + cached_input_cost + output_cost,
    }


def _get_langfuse_client() -> Any | None:
    global _langfuse_client, _langfuse_unavailable_logged
    if not LANGFUSE_ENABLED:
        return None
    if _langfuse_client is not None:
        return _langfuse_client
    if not os.getenv("LANGFUSE_PUBLIC_KEY") or not os.getenv("LANGFUSE_SECRET_KEY"):
        return None
    if os.getenv("LANGFUSE_BASE_URL") and not os.getenv("LANGFUSE_HOST"):
        os.environ["LANGFUSE_HOST"] = os.getenv("LANGFUSE_BASE_URL", "")

    try:
        from langfuse import get_client

        _langfuse_client = get_client()
        return _langfuse_client
    except Exception as exc:
        if not _langfuse_unavailable_logged:
            logger.warning("[Langfuse] Tracing disabled because SDK initialization failed: %s", str(exc)[:160])
            _langfuse_unavailable_logged = True
        return None


def flush_langfuse() -> None:
    client = _get_langfuse_client()
    if not client:
        return
    try:
        client.flush()
    except Exception as exc:
        logger.warning("[Langfuse] Flush failed: %s", str(exc)[:160])


def _langfuse_tags(tag: str, target: ModelTarget) -> list[str]:
    route_tag = tag.lower().replace("/", "_").replace(" ", "_")
    return ["interviewer", "llm", f"route_{route_tag}", f"provider_{target.provider}"]


def _langfuse_attribute_context(tag: str, target: ModelTarget) -> Any:
    try:
        from langfuse import propagate_attributes

        return propagate_attributes(
            tags=_langfuse_tags(tag, target),
            metadata={"provider": target.provider, "route_tag": tag},
        )
    except Exception:
        return contextlib.nullcontext()


def _langfuse_input(
    *,
    user_prompt: str,
    system_prompt: str,
    json_mode: bool,
    temperature: float,
    max_tokens: int,
) -> Any:
    if LANGFUSE_CAPTURE_LLM_IO:
        return {"messages": _messages(user_prompt, system_prompt)}
    return {
        "user_prompt_chars": len(user_prompt),
        "system_prompt_chars": len(system_prompt),
        "json_mode": json_mode,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }


def _langfuse_output(text: str) -> Any:
    if LANGFUSE_CAPTURE_LLM_IO:
        return text
    return {"output_chars": len(text)}


def _call_target_with_trace(
    target: ModelTarget,
    *,
    user_prompt: str,
    system_prompt: str,
    json_mode: bool,
    temperature: float,
    max_tokens: int,
    tag: str,
    attempt: int,
) -> LLMResult:
    langfuse = _get_langfuse_client()
    if not langfuse:
        return _call_target(
            target,
            user_prompt=user_prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    generation = None
    result: LLMResult | None = None
    try:
        with _langfuse_attribute_context(tag, target):
            with langfuse.start_as_current_observation(
                as_type="generation",
                name=f"llm-{tag.lower().replace('/', '-')}",
                model=target.model,
                input=_langfuse_input(
                    user_prompt=user_prompt,
                    system_prompt=system_prompt,
                    json_mode=json_mode,
                    temperature=temperature,
                    max_tokens=max_tokens,
                ),
                metadata={
                    "provider": target.provider,
                    "route_tag": tag,
                    "attempt": attempt,
                    "prompt_chars": len(system_prompt) + len(user_prompt),
                    "capture_llm_io": LANGFUSE_CAPTURE_LLM_IO,
                },
            ) as generation:
                try:
                    result = _call_target(
                        target,
                        user_prompt=user_prompt,
                        system_prompt=system_prompt,
                        json_mode=json_mode,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                except Exception as exc:
                    generation.update(
                        level="ERROR",
                        status_message=str(exc)[:500],
                        metadata={"provider": target.provider, "route_tag": tag, "attempt": attempt},
                    )
                    raise
                generation.update(
                    output=_langfuse_output(result.text),
                    usage_details=result.usage_details,
                    cost_details=result.cost_details,
                    metadata={
                        "provider": target.provider,
                        "cost_type": "estimated_deployment_cost",
                        "route_tag": tag,
                        "attempt": attempt,
                        "output_chars": len(result.text),
                    },
                )
                return result
    except Exception as exc:
        if result is not None:
            logger.warning("[Langfuse] Trace export failed after LLM success: %s", str(exc)[:160])
            return result
        if generation is None:
            logger.warning("[Langfuse] Trace start failed; retrying LLM without trace: %s", str(exc)[:160])
            return _call_target(
                target,
                user_prompt=user_prompt,
                system_prompt=system_prompt,
                json_mode=json_mode,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        raise


def _is_rate_limit_error(error_msg: str) -> bool:
    lowered = error_msg.lower()
    return any(item in lowered for item in ("rate_limit", "quota", "429", "too many requests"))


def _is_auth_or_forbidden_error(error_msg: str) -> bool:
    lowered = error_msg.lower()
    return any(item in lowered for item in ("http 401", "http 403", "unauthorized", "forbidden", "error code: 1010"))


def _provider_available(provider: str) -> bool:
    if provider in _disabled_providers:
        return False
    if provider == "groq":
        return bool(_groq_client)
    if provider == "cerebras":
        return bool(CEREBRAS_API_KEY)
    return False


def _truncate_prompt(user_prompt: str, system_prompt: str, *, tag: str) -> str:
    total_chars = len(system_prompt) + len(user_prompt)
    if total_chars <= 8000:
        return user_prompt
    logger.warning("[LLM/%s] Prompt too large (%s chars), truncating user_prompt", tag, total_chars)
    # Prompts in this service put the required JSON schema and scoring rules at
    # the end. Keeping only the prefix silently removed that contract and caused
    # providers to return plausible, but incompatible, nested JSON objects.
    budget = max(1000, 7000 - len(system_prompt))
    marker = "\n... (middle evidence truncated; follow the schema below) ...\n"
    usable = max(500, budget - len(marker))
    head_chars = int(usable * 0.58)
    tail_chars = usable - head_chars
    return user_prompt[:head_chars] + marker + user_prompt[-tail_chars:]


def _balanced_targets(tag: str, targets: list[ModelTarget], enabled: bool) -> list[ModelTarget]:
    if not enabled or len(targets) < 2:
        return targets
    counter = _route_counters.get(tag, 0)
    _route_counters[tag] = counter + 1
    offset = counter % len(targets)
    return targets[offset:] + targets[:offset]


def _messages(user_prompt: str, system_prompt: str) -> list[dict[str, str]]:
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_prompt})
    return messages


def _call_groq_model(
    *,
    model: str,
    user_prompt: str,
    system_prompt: str,
    json_mode: bool,
    temperature: float,
    max_tokens: int,
) -> LLMResult:
    if not _groq_client:
        raise RuntimeError("GROQ_API_KEY is not configured")

    kwargs: dict[str, Any] = {
        "model": model,
        "messages": _messages(user_prompt, system_prompt),
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if model.lower().startswith("openai/gpt-oss-"):
        # GPT-OSS defaults to medium reasoning. Small extraction calls can use
        # their entire completion budget on hidden reasoning and return no
        # answer; low reasoning reserves room for the requested JSON object.
        kwargs["reasoning_effort"] = "low"
        kwargs["reasoning_format"] = "hidden"
    if json_mode:
        # Some Groq-hosted OSS models reject OpenAI JSON mode even when they
        # follow JSON instructions well. Keep the prompt strict and avoid the
        # 400s that were slowing the prep/report path.
        if not model.lower().startswith("qwen/"):
            kwargs["response_format"] = {"type": "json_object"}

    response = _groq_client.chat.completions.create(**kwargs)
    text = response.choices[0].message.content.strip() if response.choices else ""
    usage_details = _extract_usage_details(getattr(response, "usage", None))
    return LLMResult(text=text, usage_details=usage_details, cost_details=_cost_details("groq", model, usage_details))


def _call_cerebras_model(
    *,
    model: str,
    user_prompt: str,
    system_prompt: str,
    json_mode: bool,
    temperature: float,
    max_tokens: int,
) -> LLMResult:
    if not CEREBRAS_API_KEY:
        raise RuntimeError("CEREBRAS_API_KEY is not configured")

    payload: dict[str, Any] = {
        "model": model,
        "messages": _messages(user_prompt, system_prompt),
        "temperature": temperature,
        "max_completion_tokens": max_tokens,
        "stream": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    request = urllib.request.Request(
        f"{CEREBRAS_BASE_URL}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {CEREBRAS_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        retry_after = exc.headers.get("retry-after") if exc.headers else None
        raise RuntimeError(f"Cerebras HTTP {exc.code}: {details} retry_after={retry_after}") from exc

    choices = data.get("choices") or []
    if not choices:
        usage_details = _extract_usage_details(data.get("usage"))
        return LLMResult(text="", usage_details=usage_details, cost_details=_cost_details("cerebras", model, usage_details))
    message = choices[0].get("message") or {}
    usage_details = _extract_usage_details(data.get("usage"))
    return LLMResult(
        text=str(message.get("content") or "").strip(),
        usage_details=usage_details,
        cost_details=_cost_details("cerebras", model, usage_details),
    )


def _call_target(
    target: ModelTarget,
    *,
    user_prompt: str,
    system_prompt: str,
    json_mode: bool,
    temperature: float,
    max_tokens: int,
) -> LLMResult:
    if target.provider == "groq":
        return _call_groq_model(
            model=target.model,
            user_prompt=user_prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if target.provider == "cerebras":
        return _call_cerebras_model(
            model=target.model,
            user_prompt=user_prompt,
            system_prompt=system_prompt,
            json_mode=json_mode,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    raise ValueError(f"Unsupported LLM provider: {target.provider}")


def _call_models(
    *,
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.7,
    max_tokens: int = 500,
    targets: Iterable[ModelTarget],
    tag: str,
    balance_providers: bool = False,
    preserve_evidence: bool = False,
) -> str:
    if not preserve_evidence:
        user_prompt = _truncate_prompt(user_prompt, system_prompt, tag=tag)
    target_list = _balanced_targets(tag, list(targets), balance_providers)

    for target in target_list:
        if not _provider_available(target.provider):
            logger.info("[LLM/%s] Skipping %s:%s because API key is not configured", tag, target.provider, target.model)
            continue

        for attempt in range(3):
            try:
                prompt_chars = len(system_prompt) + len(user_prompt)
                logger.info(
                    "[LLM/%s] Calling provider=%s model=%s attempt=%s/3 temp=%s prompt=%s chars",
                    tag,
                    target.provider,
                    target.model,
                    attempt + 1,
                    temperature,
                    prompt_chars,
                )
                t0 = time.time()
                result = _call_target_with_trace(
                    target,
                    user_prompt=user_prompt,
                    system_prompt=system_prompt,
                    json_mode=json_mode,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    tag=tag,
                    attempt=attempt + 1,
                )
                elapsed = round(time.time() - t0, 2)
                if not result.text:
                    logger.warning("[LLM/%s] %s:%s returned empty text after %ss", tag, target.provider, target.model, elapsed)
                    continue
                logger.info("[LLM/%s] OK provider=%s model=%s elapsed=%ss | %s...", tag, target.provider, target.model, elapsed, result.text[:120])
                return result.text
            except Exception as exc:
                error_msg = str(exc)
                is_quota = _is_rate_limit_error(error_msg)
                is_auth = _is_auth_or_forbidden_error(error_msg)
                logger.warning(
                    "[LLM/%s] ERROR %s | provider=%s model=%s attempt=%s quota=%s auth=%s | %s",
                    tag,
                    type(exc).__name__,
                    target.provider,
                    target.model,
                    attempt + 1,
                    is_quota,
                    is_auth,
                    error_msg[:240],
                )
                if is_auth:
                    _disabled_providers.add(target.provider)
                    logger.warning("[LLM/%s] Disabling provider=%s for this process after auth/forbidden failure", tag, target.provider)
                    break
                if is_quota and attempt < 2:
                    wait = 2 ** (attempt + 1)
                    logger.info("[LLM/%s] Rate limited, waiting %ss before retry", tag, wait)
                    time.sleep(wait)
                else:
                    break

    logger.error("[LLM/%s] CRITICAL: All configured models exhausted. Returning empty fallback.", tag)
    return ""


def call_llm_stream(
    user_prompt: str,
    system_prompt: str = "",
    *,
    on_delta: Callable[[str], None] | None = None,
    temperature: float = 0.35,
    max_tokens: int = 850,
) -> str:
    """Real provider deltas for verbal turns, without live-path backoff sleeps.

    Retry only before any content was emitted. Once streaming starts, another
    completion could produce contradictory speech, so the caller owns recovery.
    Preserve the whole current answer; context selection happens in the planner.
    """
    # Verbal interviewing has its own low-latency route. Keep the existing
    # DSA planner and cold report routes untouched; operators can select 120B
    # here when richer live reasoning matters more than first-speech latency.
    verbal_primary = os.getenv("GROQ_INTERVIEW_STREAM_PRIMARY", "openai/gpt-oss-20b")
    targets = [ModelTarget("groq", verbal_primary), ModelTarget("groq", GROQ_LIVE_PRIMARY), ModelTarget("cerebras", CEREBRAS_LIVE_PRIMARY),
               ModelTarget("groq", GROQ_LIVE_FALLBACK)]
    for target in targets:
        if not _provider_available(target.provider):
            continue
        chunks: list[str] = []
        started = time.monotonic()
        first_delta_ms = None
        try:
            if target.provider == "groq":
                kwargs = {"model": target.model, "messages": _messages(user_prompt, system_prompt),
                          "temperature": temperature, "max_tokens": max_tokens, "stream": True}
                if target.model.startswith("openai/gpt-oss-"):
                    # GPT-OSS uses include_reasoning, not the other models'
                    # reasoning_format. Read content deltas only in either case.
                    kwargs.update(reasoning_effort="low", include_reasoning=False)
                # Provider-enforced JSON can buffer the whole object before
                # yielding content. The validated decision header + local schema
                # provide the contract without delaying candidate-facing speech.
                with _groq_client.with_options(timeout=12.0, max_retries=0).chat.completions.create(**kwargs) as stream:
                    for chunk in stream:
                        delta = chunk.choices[0].delta.content if chunk.choices else None
                        if delta:
                            if first_delta_ms is None:
                                first_delta_ms = round((time.monotonic() - started) * 1000)
                            chunks.append(delta)
                            if on_delta:
                                on_delta(delta)
            else:
                payload = {"model": target.model, "messages": _messages(user_prompt, system_prompt),
                           "temperature": temperature, "max_completion_tokens": max_tokens, "stream": True}
                request = urllib.request.Request(f"{CEREBRAS_BASE_URL}/chat/completions",
                    data=json.dumps(payload).encode(), headers={"Authorization": f"Bearer {CEREBRAS_API_KEY}",
                    "Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(request, timeout=12) as stream:
                    for line in stream:
                        line = line.decode("utf-8").strip()
                        if not line.startswith("data:") or line == "data: [DONE]":
                            continue
                        data = json.loads(line[5:].strip())
                        choices = data.get("choices") or []
                        delta = (choices[0].get("delta") or {}).get("content") if choices else None
                        if delta:
                            if first_delta_ms is None:
                                first_delta_ms = round((time.monotonic() - started) * 1000)
                            chunks.append(delta)
                            if on_delta:
                                on_delta(delta)
            if chunks:
                logger.info("[LLM/live-stream] provider=%s model=%s first_delta_ms=%s chunks=%s elapsed_ms=%s",
                    target.provider, target.model, first_delta_ms, len(chunks), round((time.monotonic() - started) * 1000))
                return "".join(chunks).strip()
        except Exception as exc:
            if chunks:
                raise
            logger.warning("[LLM/live-stream] %s:%s unavailable (%s)", target.provider, target.model, type(exc).__name__)
    raise RuntimeError("No live streaming provider available")


def call_llm(
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.7,
    max_tokens: int = 500,
) -> str:
    """Hot-path LLM for live interview planner/grader/follow-up turns."""
    return _call_models(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        json_mode=json_mode,
        temperature=temperature,
        max_tokens=max_tokens,
        targets=[
            ModelTarget("groq", GROQ_LIVE_PRIMARY),
            ModelTarget("groq", GROQ_LIVE_FALLBACK),
            ModelTarget("groq", GROQ_LIVE_FINAL),
            ModelTarget("cerebras", CEREBRAS_LIVE_PRIMARY),
            ModelTarget("cerebras", CEREBRAS_LIVE_FALLBACK),
        ],
        tag="Live/Mixed",
        balance_providers=False,
    )


def call_gemini(
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.5,
    max_tokens: int = 500,
    preserve_evidence: bool = False,
) -> str:
    """
    Cold-path synthesis for resume parsing/review, question files, and final evaluation.

    The function name is kept for compatibility with existing service imports.
    """
    return _call_models(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        json_mode=json_mode,
        temperature=temperature,
        max_tokens=max_tokens,
        targets=[
            ModelTarget("groq", GROQ_COLD_PRIMARY),
            ModelTarget("groq", GROQ_COLD_FALLBACK),
            ModelTarget("cerebras", CEREBRAS_COLD_PRIMARY),
            ModelTarget("cerebras", CEREBRAS_COLD_FALLBACK),
        ],
        tag="Cold/CerebrasGroq",
        preserve_evidence=preserve_evidence,
    )


def call_resume_section_llm(
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.1,
    max_tokens: int = 260,
) -> str:
    """Cheap, bounded section-level resume QA before the final synthesis.

    Resume text is deliberately segmented before it reaches this route.  That
    keeps the small model focused on one section and avoids repeatedly sending
    a whole PDF to a model that is only asked to spot clarity or evidence gaps.

    Groq's gpt-oss-20b currently returns ``json_validate_failed`` for its
    server-enforced JSON mode on some otherwise valid resume prompts. The
    prompts still require one JSON object and callers validate it locally, but
    the transport is deliberately plain text to prevent those 400 responses.
    """
    return _call_models(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        json_mode=False,
        temperature=temperature,
        max_tokens=max_tokens,
        targets=[ModelTarget("groq", "openai/gpt-oss-20b")],
        tag="Resume/Section/Groq",
    )


def call_resume_synthesis_llm(
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.2,
    max_tokens: int = 900,
) -> str:
    """Final candidate-facing resume insights after deterministic comparison."""
    return _call_models(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        # Groq occasionally rejects otherwise useful GPT-OSS generations with
        # json_validate_failed. The prompt requires JSON and the caller parses
        # it locally, avoiding provider-side rejection of the whole insight.
        json_mode=False,
        temperature=temperature,
        max_tokens=max_tokens,
        targets=[
            ModelTarget("groq", "openai/gpt-oss-120b"),
            ModelTarget("groq", "qwen/qwen3.6-27b"),
            ModelTarget("cerebras", CEREBRAS_COLD_PRIMARY),
        ],
        tag="Resume/Synthesis/Groq",
    )


def call_resume_alignment_llm(
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.1,
    max_tokens: int = 900,
) -> str:
    """Extract an auditable requirement schema from a supplied job description."""
    return _call_models(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        json_mode=json_mode,
        temperature=temperature,
        max_tokens=max_tokens,
        targets=[
            ModelTarget("groq", "qwen/qwen3.6-27b"),
            ModelTarget("groq", "openai/gpt-oss-20b"),
        ],
        tag="Resume/AlignmentRequirements/Groq",
    )


def call_behavior_summary_llm(
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.3,
    max_tokens: int = 900,
) -> str:
    """Cold-path behavior profile updates, preferring high-quality synthesis."""
    return _call_models(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        json_mode=json_mode,
        temperature=temperature,
        max_tokens=max_tokens,
        targets=[
            ModelTarget("groq", GROQ_SUMMARY_PRIMARY),
            ModelTarget("groq", GROQ_SUMMARY_FALLBACK),
            ModelTarget("cerebras", CEREBRAS_SUMMARY_PRIMARY),
        ],
        tag="BehaviorSummary/CerebrasGroq",
    )


def call_post_interview_chat_llm(
    user_prompt: str,
    system_prompt: str = "",
    json_mode: bool = True,
    temperature: float = 0.25,
    max_tokens: int = 800,
) -> str:
    """Grounded post-interview coaching chat. Separate from the live voice path."""
    return _call_models(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        json_mode=json_mode,
        temperature=temperature,
        max_tokens=max_tokens,
        targets=[
            ModelTarget("groq", GROQ_CHAT_PRIMARY),
            ModelTarget("groq", GROQ_CHAT_FALLBACK),
            ModelTarget("groq", GROQ_CHAT_FINAL),
            ModelTarget("cerebras", CEREBRAS_LIVE_PRIMARY),
        ],
        tag="PostChat/Groq",
    )
