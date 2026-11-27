import json
import logging
import os
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.interview_question_models import TaggedInterviewQuestion
from backend.leetcode_database import LeetCodeSessionLocal

logger = logging.getLogger("interviewer.interview_questions")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")


def _normalize_value(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return value.strip().lower().replace(" ", "_")


def _normalize_values(values: Optional[List[str]]) -> List[str]:
    normalized = []
    for value in values or []:
        cleaned = _normalize_value(value)
        if cleaned and cleaned not in normalized:
            normalized.append(cleaned)
    return normalized


def _question_to_dict(question: TaggedInterviewQuestion) -> Dict[str, Any]:
    return {
        "question_id": question.question_id,
        "question_text": question.question_text,
        "round_type": question.round_type,
        "difficulty": question.difficulty,
        "tags": question.tags or [],
        "job_profiles": question.job_profiles or [],
        "company": question.company,
        "role_tags": question.role_tags or [],
        "company_asked_tags": question.company_asked_tags or [],
        "company_suggest_tags": question.company_suggest_tags or [],
        "topics_tags": question.topics_tags or [],
    }


class InterviewQuestionService:
    """Read-only retrieval from the curated tagged non-LeetCode question bank."""

    def __init__(self, db: Optional[Session] = None):
        self._external_db = db

    def _session(self):
        if self._external_db is not None:
            return self._external_db, False
        if LeetCodeSessionLocal is None:
            raise RuntimeError("SUPABASE_DATABASE_URL is not configured")
        return LeetCodeSessionLocal(), True

    def _rest_get(self, params: dict[str, str]) -> list[dict]:
        if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY are required for REST fallback")

        query = urllib.parse.urlencode(params, safe="(),.*{}")
        url = f"{SUPABASE_URL}/rest/v1/interview_questions_tagged?{query}"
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

    def _rank_rows(
        self,
        rows: List[Dict[str, Any]],
        role_tags: List[str],
        topic_tags: List[str],
        skill_tags: List[str],
        company: Optional[str],
        target_difficulty: Optional[int],
        limit: int,
    ) -> List[Dict[str, Any]]:
        def score(row: Dict[str, Any]):
            asked_tags = set(row.get("company_asked_tags") or [])
            suggested_tags = set(row.get("company_suggest_tags") or [])
            row_roles = set(row.get("role_tags") or [])
            row_topics = set(row.get("topics_tags") or [])
            company_score = 0 if company and company in asked_tags else 1 if company and company in suggested_tags else 2
            role_score = -len(row_roles.intersection(role_tags))
            topic_score = -len(row_topics.intersection(topic_tags))
            skill_score = -len(row_topics.intersection(skill_tags))
            difficulty = int(row.get("difficulty") or 3)
            difficulty_score = abs(difficulty - target_difficulty) if target_difficulty else 0
            return (company_score, role_score, topic_score, skill_score, difficulty_score, row.get("question_id", ""))

        return sorted(rows, key=score)[:limit]

    def _get_questions_rest(
        self,
        round_type: str,
        role_tags: List[str],
        topic_tags: List[str],
        skill_tags: List[str],
        company: Optional[str],
        target_difficulty: Optional[int],
        limit: int,
    ) -> List[Dict[str, Any]]:
        params = {
            "select": "question_id,question_text,round_type,difficulty,tags,job_profiles,company,role_tags,company_asked_tags,company_suggest_tags,topics_tags",
            "round_type": f"eq.{round_type}",
            "limit": str(max(limit * 8, 40)),
        }
        if topic_tags:
            params["topics_tags"] = f"ov.{{{','.join(topic_tags)}}}"
        if role_tags:
            params["role_tags"] = f"ov.{{{','.join(role_tags)}}}"
        rows = self._rest_get(params)
        return self._rank_rows(rows, role_tags, topic_tags, skill_tags, company, target_difficulty, limit)

    def get_interview_questions(
        self,
        round_type: str,
        tags: Optional[List[str]] = None,
        job_profile: Optional[str] = None,
        company: Optional[str] = None,
        target_difficulty: Optional[int] = None,
        limit: int = 10,
        role_tags: Optional[List[str]] = None,
        topic_tags: Optional[List[str]] = None,
        skill_tags: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        normalized_round_type = _normalize_value(round_type)
        if normalized_round_type == "normal":
            normalized_round_type = "technical_theory"
        normalized_topic_tags = _normalize_values(topic_tags if topic_tags is not None else tags)
        normalized_role_tags = _normalize_values(role_tags)
        normalized_job_profile = _normalize_value(job_profile)
        if normalized_job_profile and normalized_job_profile not in normalized_role_tags:
            normalized_role_tags.append(normalized_job_profile)
        normalized_skill_tags = _normalize_values(skill_tags)
        normalized_company = _normalize_value(company)

        if not normalized_round_type:
            return []

        try:
            db, should_close = self._session()
        except RuntimeError:
            logger.info("[InterviewQuestions] Postgres session unavailable; using Supabase REST fallback")
            return self._get_questions_rest(
                normalized_round_type,
                normalized_role_tags,
                normalized_topic_tags,
                normalized_skill_tags,
                normalized_company,
                target_difficulty,
                limit,
            )

        try:
            query = db.query(TaggedInterviewQuestion).filter(
                TaggedInterviewQuestion.round_type == normalized_round_type,
            )
            if normalized_topic_tags:
                query = query.filter(TaggedInterviewQuestion.topics_tags.overlap(normalized_topic_tags))

            candidates = []
            if normalized_role_tags:
                candidates = (
                    query.filter(TaggedInterviewQuestion.role_tags.overlap(normalized_role_tags))
                    .order_by(TaggedInterviewQuestion.question_id)
                    .limit(max(limit * 8, 40))
                    .all()
                )
            if not candidates:
                # A topic match is still useful when the selected role has no
                # curated row yet, so use it as a controlled fallback.
                candidates = query.order_by(TaggedInterviewQuestion.question_id).limit(max(limit * 8, 40)).all()

            return self._rank_rows(
                [_question_to_dict(question) for question in candidates],
                normalized_role_tags,
                normalized_topic_tags,
                normalized_skill_tags,
                normalized_company,
                target_difficulty,
                limit,
            )
        except SQLAlchemyError as exc:
            logger.warning("[InterviewQuestions] Postgres lookup failed; using Supabase REST fallback: %s", exc)
            return self._get_questions_rest(
                normalized_round_type,
                normalized_role_tags,
                normalized_topic_tags,
                normalized_skill_tags,
                normalized_company,
                target_difficulty,
                limit,
            )
        finally:
            if should_close:
                db.close()


interview_question_service = InterviewQuestionService()
