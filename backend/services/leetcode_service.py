import logging
import json
import os
import urllib.parse
import urllib.request
from collections import OrderedDict
from typing import Any, Dict, Iterable, Optional

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.leetcode_database import LeetCodeSessionLocal
from backend.leetcode_models import CompanyLeetCodeQuestions, LeetCodeQuestion
from backend.services.cache_service import cache_service

logger = logging.getLogger("interviewer.leetcode_service")


DIFFICULTY_KEYS = ("easy", "medium", "hard")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")


def _normalize_company(company: str) -> str:
    return (company or "").strip().lower().replace(" ", "_")


def _question_to_dict(question: LeetCodeQuestion) -> Dict[str, Any]:
    return {
        "question_id": question.question_id,
        "title": question.title,
        "difficulty": question.difficulty,
        "content": question.content,
        "followup": question.followup,
        "python_code": question.python_code,
        "analysis": question.analysis,
        "annotated_code": question.annotated_code,
        "test_cases": question.test_cases,
        "source_file": question.source_file,
    }


def _dedupe_preserve_order(values: Iterable[str]) -> list[str]:
    seen = OrderedDict()
    for value in values:
        value = str(value).strip()
        if value:
            seen[value] = None
    return list(seen.keys())


class LeetCodeLookupService:
    """Read-only lookup layer for company-mode DSA question selection."""

    def __init__(self, db: Optional[Session] = None):
        self._external_db = db

    def _session(self):
        if self._external_db is not None:
            return self._external_db, False
        if LeetCodeSessionLocal is None:
            raise RuntimeError("SUPABASE_DATABASE_URL is not configured")
        return LeetCodeSessionLocal(), True

    def _rest_get(self, table: str, params: dict[str, str]) -> list[dict]:
        if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY are required for REST fallback")

        query = urllib.parse.urlencode(params, safe="(),.*")
        url = f"{SUPABASE_URL}/rest/v1/{table}?{query}"
        request = urllib.request.Request(
            url,
            headers={
                "apikey": SUPABASE_PUBLISHABLE_KEY,
                "Authorization": f"Bearer {SUPABASE_PUBLISHABLE_KEY}",
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    def _get_company_questions_rest(
        self,
        company: str,
        limit_per_difficulty: Optional[int] = None,
    ) -> Dict[str, Any]:
        normalized_company = _normalize_company(company)
        mappings = self._rest_get(
            "company_leetcode_questions",
            {
                "company": f"eq.{normalized_company}",
                "select": "company,easy,medium,hard",
                "limit": "1",
            },
        )
        if not mappings:
            return {"company": normalized_company, "easy": [], "medium": [], "hard": []}

        mapping = mappings[0]
        grouped_ids = {
            "easy": _dedupe_preserve_order(mapping.get("easy") or []),
            "medium": _dedupe_preserve_order(mapping.get("medium") or []),
            "hard": _dedupe_preserve_order(mapping.get("hard") or []),
        }
        all_ids = _dedupe_preserve_order(grouped_ids["easy"] + grouped_ids["medium"] + grouped_ids["hard"])
        questions = []
        if all_ids:
            in_filter = "in.(" + ",".join(all_ids) + ")"
            questions = self._rest_get(
                "leetcode_questions",
                {
                    "question_id": in_filter,
                    "select": "question_id,title,difficulty,content,followup,python_code,analysis,annotated_code,test_cases,source_file",
                },
            )
        by_id = {str(item.get("question_id")): item for item in questions}

        result = {"company": normalized_company}
        for difficulty in DIFFICULTY_KEYS:
            ids = grouped_ids[difficulty]
            if limit_per_difficulty:
                ids = ids[:limit_per_difficulty]
            result[difficulty] = [
                by_id.get(question_id, {"question_id": question_id, "missing_details": True})
                for question_id in ids
            ]
        return result

    def get_company_questions(
        self,
        company: str,
        limit_per_difficulty: Optional[int] = None,
    ) -> Dict[str, Any]:
        normalized_company = _normalize_company(company)
        cache_key = cache_service.key(
            "company", "leetcode", normalized_company, "limit", limit_per_difficulty or "all"
        )
        cached = cache_service.get_json(cache_key)
        if isinstance(cached, dict):
            return cached
        try:
            db, should_close = self._session()
        except RuntimeError:
            logger.info("[LeetCode] Postgres session unavailable; using Supabase REST fallback")
            result = self._get_company_questions_rest(normalized_company, limit_per_difficulty)
            cache_service.set_json(cache_key, result, 24 * 60 * 60)
            return result
        try:
            mapping = (
                db.query(CompanyLeetCodeQuestions)
                .filter(CompanyLeetCodeQuestions.company == normalized_company)
                .first()
            )
            if not mapping:
                result = {"company": normalized_company, "easy": [], "medium": [], "hard": []}
                cache_service.set_json(cache_key, result, 24 * 60 * 60)
                return result

            grouped_ids = {
                "easy": _dedupe_preserve_order(mapping.easy or []),
                "medium": _dedupe_preserve_order(mapping.medium or []),
                "hard": _dedupe_preserve_order(mapping.hard or []),
            }
            all_ids = _dedupe_preserve_order(
                grouped_ids["easy"] + grouped_ids["medium"] + grouped_ids["hard"]
            )
            questions = (
                db.query(LeetCodeQuestion)
                .filter(LeetCodeQuestion.question_id.in_(all_ids))
                .all()
                if all_ids
                else []
            )
            by_id = {q.question_id: _question_to_dict(q) for q in questions}

            result = {"company": normalized_company}
            for difficulty in DIFFICULTY_KEYS:
                ids = grouped_ids[difficulty]
                if limit_per_difficulty:
                    ids = ids[:limit_per_difficulty]
                result[difficulty] = [
                    by_id.get(question_id, {"question_id": question_id, "missing_details": True})
                    for question_id in ids
                ]
            cache_service.set_json(cache_key, result, 24 * 60 * 60)
            return result
        except SQLAlchemyError as exc:
            logger.warning("[LeetCode] Postgres lookup failed; using Supabase REST fallback: %s", exc)
            result = self._get_company_questions_rest(normalized_company, limit_per_difficulty)
            cache_service.set_json(cache_key, result, 24 * 60 * 60)
            return result
        finally:
            if should_close:
                db.close()

    def list_companies(self) -> list[str]:
        db, should_close = self._session()
        try:
            rows = db.query(CompanyLeetCodeQuestions.company).order_by(CompanyLeetCodeQuestions.company).all()
            return [row[0] for row in rows]
        finally:
            if should_close:
                db.close()


leetcode_lookup_service = LeetCodeLookupService()
