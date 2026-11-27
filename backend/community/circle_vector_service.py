"""Best-effort semantic discovery for public Community Circles.

Postgres remains the source of truth for visibility, eligibility, and the
final catalogue.  When an Upstash Vector index with a hosted embedding model
is configured, this module ranks *public* circle mottos semantically.  A
small local relevance-vector fallback keeps the prototype useful when the
optional service is not configured or is temporarily unavailable.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Iterable, TYPE_CHECKING

if TYPE_CHECKING:
    from backend.community.models import CommunityCircle


logger = logging.getLogger("interviewer.community.circle_vector")

VECTOR_NAMESPACE = "community-circles-v1"
VECTOR_TIMEOUT_SECONDS = 0.65
VECTOR_SEARCH_CACHE_SECONDS = 30.0


@dataclass(frozen=True)
class CircleSearchDocument:
    circle_id: int
    text: str


@dataclass(frozen=True)
class _SearchCacheEntry:
    circle_ids: list[int]
    expires_at: float


class CircleVectorService:
    """Tiny REST client so the FastAPI backend has no extra runtime SDK."""

    def __init__(self) -> None:
        self.base_url = os.getenv("UPSTASH_VECTOR_REST_URL", "").strip().rstrip("/")
        self.token = os.getenv("UPSTASH_VECTOR_REST_TOKEN", "").strip()
        self.namespace = (os.getenv("UPSTASH_VECTOR_NAMESPACE") or VECTOR_NAMESPACE).strip() or VECTOR_NAMESPACE

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.token)

    def _request(self, path: str, payload: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        request = urllib.request.Request(
            f"{self.base_url}/{path.lstrip('/')}",
            data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "TheInterviewer/0.3 community-circle-search",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=VECTOR_TIMEOUT_SECONDS) as response:
                decoded = json.loads(response.read().decode("utf-8"))
            if not isinstance(decoded, dict) or decoded.get("error"):
                raise ValueError(str(decoded.get("error") if isinstance(decoded, dict) else "invalid vector response"))
            return decoded
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
            # Vector discovery is an enhancement.  Never make typing a search
            # query fail just because the optional semantic provider is down.
            logger.info("[Community] Vector lookup unavailable; using local relevance: %s", exc)
            return None

    def index_documents(self, documents: Iterable[CircleSearchDocument]) -> bool:
        rows = [
            {
                "id": f"circle:{document.circle_id}",
                "data": document.text,
                "metadata": {"circle_id": document.circle_id, "visibility": "public", "kind": "community_circle"},
            }
            for document in documents
            if document.text.strip()
        ]
        if not rows or not self.enabled:
            return False
        namespace = urllib.parse.quote(self.namespace, safe="")
        response = self._request(f"upsert-data/{namespace}", rows)
        return bool(response and response.get("result") == "Success")

    def search(self, query: str, *, top_k: int = 100) -> list[int] | None:
        if not self.enabled or not query.strip():
            return None
        namespace = urllib.parse.quote(self.namespace, safe="")
        response = self._request(
            f"query-data/{namespace}",
            {"data": query.strip(), "topK": max(1, min(top_k, 100)), "includeMetadata": True},
        )
        if response is None:
            return None
        result = response.get("result")
        if not isinstance(result, list):
            return []
        circle_ids: list[int] = []
        seen: set[int] = set()
        for item in result:
            if not isinstance(item, dict):
                continue
            raw_id = item.get("id")
            metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            raw_circle_id = metadata.get("circle_id") or str(raw_id or "").removeprefix("circle:")
            try:
                circle_id = int(raw_circle_id)
            except (TypeError, ValueError):
                continue
            if circle_id > 0 and circle_id not in seen:
                seen.add(circle_id)
                circle_ids.append(circle_id)
        return circle_ids


vector_service = CircleVectorService()
_index_writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="circle-vector")
_search_cache: dict[str, _SearchCacheEntry] = {}
_search_cache_lock = threading.RLock()


def _loads(value: str | None) -> dict[str, Any]:
    try:
        parsed = json.loads(value or "{}")
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def circle_document(circle: "CommunityCircle") -> CircleSearchDocument:
    """Create the public text that is safe to send to an external index."""
    requirements = _loads(circle.requirements_json)
    terms: list[str] = []
    for key in ("target_roles", "skills", "degrees"):
        values = requirements.get(key)
        if isinstance(values, list):
            terms.extend(str(value).strip() for value in values if str(value).strip())
    for key, label in (
        ("min_readiness_score", "placement readiness"),
        ("min_leetcode_score", "leetcode score"),
        ("min_leetcode_solved", "leetcode practice"),
        ("min_github_score", "github portfolio score"),
        ("min_github_repositories", "github repositories"),
    ):
        if requirements.get(key) is not None:
            terms.append(label)
    text = " ".join(
        value.strip()
        for value in (circle.name, circle.motto, circle.description, " ".join(terms))
        if value and value.strip()
    )
    return CircleSearchDocument(circle_id=int(circle.id), text=text[:7000])


def _clear_search_cache() -> None:
    with _search_cache_lock:
        _search_cache.clear()


def _index_best_effort(documents: list[CircleSearchDocument]) -> None:
    try:
        vector_service.index_documents(documents)
    except Exception:  # pragma: no cover - defensive boundary for a background enhancement
        logger.exception("[Community] Could not index public circles for semantic discovery")


def queue_public_circle_index(circle: "CommunityCircle") -> None:
    if getattr(circle, "visibility", "") != "public" or not vector_service.enabled:
        return
    _clear_search_cache()
    _index_writer.submit(_index_best_effort, [circle_document(circle)])


def queue_public_circles_index(circles: Iterable["CommunityCircle"]) -> None:
    if not vector_service.enabled:
        return
    documents = [circle_document(circle) for circle in circles if getattr(circle, "visibility", "") == "public"]
    if not documents:
        return
    _clear_search_cache()
    _index_writer.submit(_index_best_effort, documents)


def semantic_circle_ids(query: str, *, top_k: int = 100) -> list[int] | None:
    """Return semantic order, or ``None`` when a local fallback is required."""
    normalised_query = " ".join(query.casefold().split())
    if not normalised_query or not vector_service.enabled:
        return None
    now = time.monotonic()
    with _search_cache_lock:
        cached = _search_cache.get(normalised_query)
        if cached and cached.expires_at > now:
            return list(cached.circle_ids)
        if cached:
            _search_cache.pop(normalised_query, None)
    circle_ids = vector_service.search(normalised_query, top_k=top_k)
    if circle_ids is None:
        return None
    with _search_cache_lock:
        _search_cache[normalised_query] = _SearchCacheEntry(
            circle_ids=list(circle_ids),
            expires_at=now + VECTOR_SEARCH_CACHE_SECONDS,
        )
    return circle_ids


# This is deliberately modest: it gives local development useful query
# matching without claiming that keyword matching is an embedding model.
_RELATED_TERMS: dict[str, tuple[str, ...]] = {
    "ai": ("ml", "machine", "learning", "model", "data"),
    "ml": ("ai", "machine", "learning", "model", "data"),
    "machine": ("ml", "ai", "learning", "model"),
    "learning": ("ml", "ai", "machine", "model"),
    "dsa": ("leetcode", "algorithm", "algorithms", "coding", "problem", "problems"),
    "leetcode": ("dsa", "algorithm", "coding", "problems"),
    "placement": ("career", "interview", "hiring", "job", "jobs"),
    "career": ("placement", "interview", "hiring", "job"),
    "frontend": ("react", "web", "ui", "typescript"),
    "backend": ("api", "fastapi", "database", "python", "server"),
    "data": ("analytics", "sql", "ml", "machine", "learning"),
    "project": ("portfolio", "build", "shipping", "demo"),
}


def _tokens(value: str) -> list[str]:
    return re.findall(r"[a-z0-9+#]{2,}", value.casefold())


def _expanded_vector(value: str, *, weight: float = 1.0) -> Counter[str]:
    vector: Counter[str] = Counter()
    for token in _tokens(value):
        vector[token] += weight
        for related in _RELATED_TERMS.get(token, ()):
            vector[related] += weight * 0.38
    return vector


def _cosine(left: Counter[str], right: Counter[str]) -> float:
    if not left or not right:
        return 0.0
    dot = sum(value * right.get(key, 0.0) for key, value in left.items())
    if not dot:
        return 0.0
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0


def rank_circles_by_relevance(circles: Iterable["CommunityCircle"], query: str) -> list[int]:
    """Rank visible rows locally; used only when semantic search is unavailable."""
    query_vector = _expanded_vector(query)
    query_phrase = " ".join(query.casefold().split())
    ranked: list[tuple[float, int]] = []
    for circle in circles:
        document = circle_document(circle).text
        score = _cosine(query_vector, _expanded_vector(document))
        if query_phrase and query_phrase in document.casefold():
            score += 0.26
        if score > 0:
            ranked.append((score, int(circle.id)))
    ranked.sort(key=lambda item: (-item[0], -item[1]))
    return [circle_id for _, circle_id in ranked]
