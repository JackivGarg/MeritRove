import json
import logging
from typing import Any, Optional

from backend.leetcode_database import LeetCodeSessionLocal
from backend.leetcode_models import CuratedLeetCodeQuestion

logger = logging.getLogger("interviewer.curated_leetcode")

DIFFICULTY_ORDER = {"easy": 0, "medium": 1, "hard": 2}


class CuratedLeetCodeService:
    """Supabase-backed selector for the hand-cleaned DSA prototype bank."""

    def __init__(self):
        self._cursor_by_key: dict[str, int] = {}

    def select_question(
        self,
        *,
        difficulty: str = "medium",
        preferred_topics: Optional[list[str]] = None,
        session_key: str = "default",
    ) -> Optional[dict[str, Any]]:
        rows = self._load_active_questions()
        if not rows:
            return None

        normalized_difficulty = (difficulty or "medium").strip().lower()
        if normalized_difficulty not in DIFFICULTY_ORDER:
            normalized_difficulty = "medium"
        preferred = {topic.strip().lower() for topic in preferred_topics or [] if topic and topic.strip()}

        def difficulty_ok(question: dict[str, Any]) -> bool:
            question_level = DIFFICULTY_ORDER.get(str(question.get("difficulty", "medium")).lower(), 1)
            requested_level = DIFFICULTY_ORDER[normalized_difficulty]
            if requested_level == 0:
                return question_level == 0
            if requested_level == 1:
                return question_level <= 1
            return question_level >= 1

        filtered = [row for row in rows if difficulty_ok(row)]
        if preferred:
            topic_matches = [
                row for row in filtered
                if preferred.intersection({str(topic).lower() for topic in row.get("topics", [])})
                or any(topic in str(row.get("title", "")).lower() for topic in preferred)
            ]
            if topic_matches:
                filtered = topic_matches
        if not filtered:
            filtered = rows

        key = f"{session_key}:{normalized_difficulty}:{','.join(sorted(preferred))}"
        cursor = self._cursor_by_key.get(key, 0)
        self._cursor_by_key[key] = cursor + 1
        return filtered[cursor % len(filtered)]

    def list_questions(self) -> list[dict[str, Any]]:
        return self._load_active_questions()

    def _load_active_questions(self) -> list[dict[str, Any]]:
        if LeetCodeSessionLocal is None:
            logger.warning("[CuratedLeetCode] LeetCode Supabase database is not configured")
            return []
        db = LeetCodeSessionLocal()
        try:
            rows = (
                db.query(CuratedLeetCodeQuestion)
                .filter(CuratedLeetCodeQuestion.is_active == "yes")
                .order_by(CuratedLeetCodeQuestion.difficulty.asc(), CuratedLeetCodeQuestion.question_id.asc())
                .all()
            )
            return [self._row_to_dict(row) for row in rows]
        except Exception as exc:
            logger.warning("[CuratedLeetCode] Supabase lookup failed: %s", exc)
            return []
        finally:
            db.close()

    def _row_to_dict(self, row: CuratedLeetCodeQuestion) -> dict[str, Any]:
        test_cases = row.test_cases or {}
        return {
            "question_id": row.question_id,
            "title": row.title,
            "difficulty": row.difficulty,
            "topics": row.topics or [],
            "content": row.content,
            "signature": row.signature or "",
            "examples": row.examples or [],
            "constraints": row.constraints or [],
            "starter_code": row.starter_code or {},
            "followup": row.followup or "",
            "test_cases": json.dumps(test_cases, ensure_ascii=False),
            "test_cases_available": bool(test_cases.get("public") or test_cases.get("hidden")),
            "visible_test_cases": test_cases.get("public", []),
            "source_file": "supabase:curated_leetcode_questions",
        }


curated_leetcode_service = CuratedLeetCodeService()
