"""Create and seed the curated 100-question tagged interview bank.

The legacy ``interview_questions`` table is deliberately left unchanged.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.interview_question_models import TaggedInterviewQuestion
from backend.leetcode_database import leetcode_engine
from scripts.import_interview_questions_supabase import ImportRecord, load_records


# These patterns are intentionally conservative. A question is tagged only when
# its wording directly supports the topic; company tags need external research.
TOPIC_PATTERNS: dict[str, tuple[str, ...]] = {
    "rag": ("rag", "retrieval-augmented", "retrieval augmented", "retriever", "semantic search", "vector store", "chunking"),
    "llm": ("llm", "language model", "language models", "tokenization", "context window"),
    "prompt_engineering": ("prompt engineering", "prompt template", "few-shot", "zero-shot", "prompt injection", "jailbreak"),
    "embeddings": ("embedding", "embeddings"),
    "agentic_ai": ("agentic", "agent ", "multi-agent", "tool use", "function calling", "mcp"),
    "evaluation": ("evaluation", "evaluate", "benchmark", "metrics"),
    "observability": ("observability", "tracing", "monitoring", "spans", "logs"),
    "fastapi": ("fastapi",),
    "docker": ("docker", "container", "containers"),
    "kubernetes": ("kubernetes", "k8s"),
    "sql": (" sql ", "mysql", "postgresql", "database index", "database indexes"),
    "neo4j": ("neo4j", "graph database", "cypher"),
    "api_design": (" api ", "grpc", "rest api", "restful"),
    "mlops": ("mlops", "deployment", "model serving", "model registry", "ci/cd", "pipeline"),
    "ai_ml": ("machine learning", "deep learning", "neural network", "transformer", "fine-tuning", "model training", "inference"),
    "data_science": ("statistics", "hypothesis", "feature engineering", "data quality", "data analysis", "experimentation"),
    "system_design": ("design ", "architect", "at scale", "scalability", "reliability", "multi-tenant", "distributed"),
    "behavioral": ("tell me about a time", "describe a time", "walk me through a time", "stakeholder", "conflict", "feedback", "ambiguity", "collaboration"),
}


@dataclass(frozen=True)
class TaggedRecord:
    question_id: str
    question_text: str
    round_type: str
    difficulty: int
    tags: list[str]
    job_profiles: list[str]
    company: str | None
    role_tags: list[str]
    company_asked_tags: list[str]
    company_suggest_tags: list[str]
    topics_tags: list[str]


def _contains(text: str, pattern: str) -> bool:
    if pattern.startswith(" ") or pattern.endswith(" "):
        return pattern in f" {text} "
    return pattern in text


def topic_tags_for(record: ImportRecord) -> list[str]:
    lowered = record.question_text.lower()
    tags = [
        tag for tag, patterns in TOPIC_PATTERNS.items()
        if any(_contains(lowered, pattern) for pattern in patterns)
    ]
    return sorted(set(tags or ["general"]))


def tag_record(record: ImportRecord) -> TaggedRecord:
    return TaggedRecord(
        question_id=record.question_id,
        question_text=record.question_text,
        round_type=record.round_type,
        difficulty=record.difficulty,
        tags=record.tags,
        job_profiles=record.job_profiles,
        company=record.company,
        role_tags=[record.source_role],
        company_asked_tags=[],
        company_suggest_tags=[],
        topics_tags=topic_tags_for(record),
    )


def _role_quota(records: Sequence[TaggedRecord], total: int) -> dict[str, int]:
    roles = sorted({record.role_tags[0] for record in records})
    base, remainder = divmod(total, len(roles))
    return {role: base + (1 if index < remainder else 0) for index, role in enumerate(roles)}


def _selection_score(record: TaggedRecord, selected_topics: set[str], difficulty_counts: Counter) -> tuple[int, int, str]:
    specific_topics = set(record.topics_tags) - {"general"}
    new_topics = len(specific_topics - selected_topics)
    specific_bonus = 1 if specific_topics else 0
    behavioral_bonus = 1 if record.round_type == "behavioral" else 0
    # Prefer underrepresented difficulty levels once topic coverage is equal.
    return (new_topics * 100 + specific_bonus * 10 + behavioral_bonus * 5, -difficulty_counts[record.difficulty], record.question_id)


def select_balanced(records: Sequence[TaggedRecord], limit: int = 100) -> list[TaggedRecord]:
    by_role: dict[str, list[TaggedRecord]] = defaultdict(list)
    for record in records:
        by_role[record.role_tags[0]].append(record)

    quotas = _role_quota(records, limit)
    selected: list[TaggedRecord] = []
    selected_topics: set[str] = set()
    difficulty_counts: Counter = Counter()

    for role in sorted(by_role):
        candidates = sorted(by_role[role], key=lambda item: item.question_id)
        chosen: list[TaggedRecord] = []
        for item in candidates:
            if item.round_type == "behavioral" and len(chosen) < quotas[role]:
                chosen.append(item)
                selected_topics.update(set(item.topics_tags) - {"general"})
                difficulty_counts[item.difficulty] += 1

        remaining = [item for item in candidates if item not in chosen]
        # Guarantee every available difficulty level is represented for each role.
        for difficulty in range(1, 6):
            if len(chosen) >= quotas[role]:
                break
            difficulty_candidates = [item for item in remaining if item.difficulty == difficulty]
            if not difficulty_candidates:
                continue
            item = max(difficulty_candidates, key=lambda candidate: _selection_score(candidate, selected_topics, difficulty_counts))
            chosen.append(item)
            remaining.remove(item)
            selected_topics.update(set(item.topics_tags) - {"general"})
            difficulty_counts[item.difficulty] += 1

        while len(chosen) < quotas[role] and remaining:
            item = max(remaining, key=lambda candidate: _selection_score(candidate, selected_topics, difficulty_counts))
            chosen.append(item)
            remaining.remove(item)
            selected_topics.update(set(item.topics_tags) - {"general"})
            difficulty_counts[item.difficulty] += 1
        selected.extend(chosen)

    return sorted(selected, key=lambda item: item.question_id)


def payload(record: TaggedRecord) -> dict:
    return {
        "question_id": record.question_id,
        "question_text": record.question_text,
        "round_type": record.round_type,
        "difficulty": record.difficulty,
        "tags": record.tags,
        "job_profiles": record.job_profiles,
        "company": record.company,
        "role_tags": record.role_tags,
        "company_asked_tags": record.company_asked_tags,
        "company_suggest_tags": record.company_suggest_tags,
        "topics_tags": record.topics_tags,
    }


def validate(records: Sequence[TaggedRecord]) -> None:
    if len(records) != 100:
        raise ValueError(f"Expected exactly 100 selected questions, got {len(records)}")
    ids = [record.question_id for record in records]
    normalized_questions = [re.sub(r"\s+", " ", record.question_text.strip().lower()) for record in records]
    if len(ids) != len(set(ids)) or len(normalized_questions) != len(set(normalized_questions)):
        raise ValueError("Selected records contain duplicate IDs or question text")
    for record in records:
        if not record.role_tags or not record.topics_tags:
            raise ValueError(f"Missing role or topic tags for {record.question_id}")
        if record.company_asked_tags or record.company_suggest_tags:
            raise ValueError(f"Unverified company tags found for {record.question_id}")


def summary(records: Iterable[TaggedRecord]) -> str:
    rows = list(records)
    role_counts = Counter(record.role_tags[0] for record in rows)
    topic_counts = Counter(tag for record in rows for tag in record.topics_tags)
    difficulty_counts = Counter(record.difficulty for record in rows)
    return "\n".join(
        [
            f"Selected records: {len(rows)}",
            "Roles: " + ", ".join(f"{role}={count}" for role, count in sorted(role_counts.items())),
            "Difficulties: " + ", ".join(f"{difficulty}={count}" for difficulty, count in sorted(difficulty_counts.items())),
            "Topics: " + ", ".join(f"{tag}={count}" for tag, count in topic_counts.most_common()),
        ]
    )


def create_schema() -> None:
    if leetcode_engine is None:
        raise RuntimeError("SUPABASE_DATABASE_URL or DATABASE_URL is required")
    TaggedInterviewQuestion.__table__.create(bind=leetcode_engine, checkfirst=True)
    with leetcode_engine.begin() as connection:
        for column in (
            "role_tags",
            "company_asked_tags",
            "company_suggest_tags",
            "topics_tags",
        ):
            connection.execute(
                text(
                    f"ALTER TABLE public.interview_questions_tagged "
                    f"ALTER COLUMN {column} SET DEFAULT ARRAY[]::text[]"
                )
            )
        connection.execute(text("ALTER TABLE public.interview_questions_tagged ENABLE ROW LEVEL SECURITY"))
        connection.execute(text("REVOKE ALL ON TABLE public.interview_questions_tagged FROM anon, authenticated"))


def upsert(records: Sequence[TaggedRecord]) -> None:
    if leetcode_engine is None:
        raise RuntimeError("SUPABASE_DATABASE_URL or DATABASE_URL is required")
    stmt = insert(TaggedInterviewQuestion).values([payload(record) for record in records])
    update_columns = {
        column.name: getattr(stmt.excluded, column.name)
        for column in TaggedInterviewQuestion.__table__.columns
        if column.name not in {"question_id", "created_at"}
    }
    with leetcode_engine.begin() as connection:
        connection.execute(stmt.on_conflict_do_update(index_elements=["question_id"], set_=update_columns))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the curated tagged interview question table.")
    parser.add_argument("--dry-run", action="store_true", help="Select and validate rows without modifying Supabase.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    selected = select_balanced([tag_record(record) for record in load_records()])
    validate(selected)
    print(summary(selected))
    if args.dry_run:
        print("DRY RUN - no database writes")
        return
    create_schema()
    upsert(selected)
    print("Tagged question table created and seeded.")


if __name__ == "__main__":
    main()
