import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

from dotenv import load_dotenv
from sqlalchemy.dialects.postgresql import insert

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.interview_question_models import InterviewQuestion
from backend.leetcode_database import leetcode_engine
from backend.services.company_mode_service import COMPANY_ROUND_CONFIGS, normalize_role_key

load_dotenv(ROOT_DIR / ".env")

DEFAULT_DATASET_DIR = Path(r"C:\Users\JACKIV\OneDrive\Desktop\DATASET  INTERVIEW")
DATASET_DIR = Path(os.getenv("INTERVIEW_DATASET_DIR", str(DEFAULT_DATASET_DIR)))
ROLE_QUESTION_DIR = DATASET_DIR / "role with questions"
OPENAI_ROLE_QUESTION_DIR = ROLE_QUESTION_DIR / "openAi"
RAG_QUESTION_DIR = DATASET_DIR / "QUESTIONS FOR RAG"
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
SUPABASE_WRITE_KEY = (
    os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    or os.getenv("SUPABASE_SECRET_KEY", "")
    or SUPABASE_PUBLISHABLE_KEY
)

TECHNICAL_ROUND_TAGS = tuple(
    round_config["round_key"]
    for company in ("google", "amazon", "microsoft")
    for round_config in COMPANY_ROUND_CONFIGS[company]["rounds"]
    if round_config["round_type"] == "technical_theory"
)
BEHAVIORAL_ROUND_TAGS = tuple(
    round_config["round_key"]
    for company in ("google", "amazon", "microsoft")
    for round_config in COMPANY_ROUND_CONFIGS[company]["rounds"]
    if round_config["round_type"] == "behavioral"
)

DOMAIN_KEYWORDS = {
    "rag": ("rag", "retrieval", "retrieved", "retriever", "semantic search", "dense", "sparse", "chunk size"),
    "llm": ("llm", "language model", "language models", "gpt", "tokenization", "context window", "prompt"),
    "prompt_injection": ("prompt injection", "jailbreak", "unsafe", "guardrail", "guardrails"),
    "observability": ("observability", "tracing", "spans", "monitor", "monitoring", "evals", "evaluation pipeline"),
    "agentic_ai": ("agentic", "agent ", "agents", "multi-agent", "autonomous", "tool use", "function calling", "mcp"),
    "sql": ("sql", "mysql", "database", "index", "indexes", "backup", "connections"),
    "docker": ("docker", "container", "containers", "image", "kubernetes"),
    "neo4j": ("neo4j", "graph database", "cypher"),
    "ai_ml": ("machine learning", "deep learning", "transformer", "fine-tuning", "quantization", "embeddings"),
    "ownership": ("ownership", "owned", "deliver results", "took ownership"),
    "ambiguity": ("ambiguity", "ambiguous", "incomplete information"),
    "collaboration": ("collaboration", "collaborate", "cross-functional", "stakeholders", "disagreement", "feedback"),
    "growth_mindset": ("growth mindset", "learn from feedback", "improve after feedback", "respond to feedback"),
    "googleyness": ("googleyness", "humility", "bias to action"),
    "bar_raiser": ("bar raiser", "leadership principles", "deliver measurable results"),
}

BEHAVIORAL_PATTERNS = (
    "tell me about a time",
    "describe a time",
    "walk me through a time",
    "how do you explain",
    "how do you balance",
    "what excites you",
    "what are your views",
    "which engineering jobs do you think",
    "how do you handle disagreement",
    "how do you handle feedback",
)
BEHAVIORAL_KEYWORDS = (
    "stakeholder",
    "stakeholders",
    "collaboration",
    "leadership",
    "ambiguity",
    "conflict",
    "feedback",
    "ethics",
    "ownership",
    "growth mindset",
    "bias to action",
    "cross-functional",
    "non-technical",
)
SCENARIO_KEYWORDS = (
    "how would you",
    "design ",
    "architect",
    "walk through how you",
    "suppose",
    "production",
    "at scale",
    "1 million",
    "billions",
    "ci/cd",
    "multi-tenant",
)
ADVANCED_TECHNICAL_KEYWORDS = (
    "trade-off",
    "tradeoff",
    "latency",
    "reliability",
    "graceful degradation",
    "observability",
    "hallucination",
    "fine-tuning",
    "evaluation framework",
    "governance",
    "scale",
    "routing",
    "multi-agent",
)


@dataclass
class ImportRecord:
    question_id: str
    question_text: str
    round_type: str
    difficulty: int
    tags: List[str]
    job_profiles: List[str]
    company: Optional[str]
    source_role: str
    source_level: Optional[int]
    source_file: str


def normalize_token(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", (value or "").strip().lower())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned


def normalize_question_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def strip_list_prefix(value: str) -> str:
    return re.sub(r"^\s*(?:[-*]|\d+\.)\s*", "", value).strip()


def role_key_from_path(path: Path) -> str:
    stem = path.stem
    for suffix in ("_interview_questions", "_questions"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
    return normalize_role_key(stem) or normalize_token(stem)


def canonical_role_files() -> Dict[str, Path]:
    files: Dict[str, Path] = {}
    for path in sorted(ROLE_QUESTION_DIR.glob("*_questions.json")):
        files[role_key_from_path(path)] = path
    for path in sorted(OPENAI_ROLE_QUESTION_DIR.glob("*_interview_questions.json")):
        files[role_key_from_path(path)] = path
    return files


def parse_rag_markdown() -> Dict[str, List[str]]:
    topic_questions: Dict[str, List[str]] = defaultdict(list)
    if not RAG_QUESTION_DIR.exists():
        return {}

    for path in sorted(RAG_QUESTION_DIR.glob("*.md")):
        topic = normalize_token(path.stem)
        content = path.read_text(encoding="utf-8")
        for line in content.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if re.match(r"^(?:-|\d+\.)\s+", stripped):
                question = strip_list_prefix(stripped)
                if question:
                    topic_questions[topic].append(question)
    return dict(topic_questions)


def is_behavioral_question(question_text: str) -> bool:
    lowered = question_text.lower().strip()
    if any(lowered.startswith(pattern) for pattern in BEHAVIORAL_PATTERNS):
        return True
    if "worked through ambiguity with a team" in lowered or "while working with a team" in lowered:
        return True
    return any(keyword in lowered for keyword in BEHAVIORAL_KEYWORDS)


def assign_round_type(question_text: str, rag_topics: Iterable[str]) -> str:
    lowered_topics = set(rag_topics)
    if "behavioral" in lowered_topics or "cross_functional" in lowered_topics:
        return "behavioral"
    if is_behavioral_question(question_text):
        return "behavioral"
    return "technical_theory"


def add_company_round_tags(round_type: str) -> List[str]:
    if round_type == "behavioral":
        return [
            "behavioral_round",
            "google_googleyness_leadership",
            "amazon_bar_raiser_lp",
            "microsoft_collaboration_growth",
        ]
    return [
        "technical_round",
        "google_technical_role",
        "amazon_technical_depth",
        "microsoft_technical_design",
    ]


def add_stage_tags(question_text: str, round_type: str) -> List[str]:
    lowered = question_text.lower()
    tags: List[str] = []
    if round_type == "behavioral":
        if any(token in lowered for token in ("motivation", "excites you", "why do you want", "stay up to date")):
            tags.append("hr_round")
    if round_type == "technical_theory":
        if any(token in lowered for token in ("online assessment", "oa", "mcq")):
            tags.append("oa_round")
    return tags


def infer_tags(question_text: str, role_key: str, rag_topics: Iterable[str], round_type: str) -> List[str]:
    lowered = question_text.lower()
    tags = {role_key}

    for topic in rag_topics:
        if topic not in {"behavioral", "cross_functional"}:
            tags.add(topic)

    for tag, keywords in DOMAIN_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            tags.add(tag)

    if "scenario" in lowered or any(keyword in lowered for keyword in SCENARIO_KEYWORDS):
        tags.add("scenario")
    if "system design" in lowered or "design " in lowered or "architect" in lowered:
        tags.add("system_design")
    if "tradeoff" in lowered or "trade-off" in lowered:
        tags.add("tradeoffs")
    if "evaluation" in lowered or "evaluate" in lowered:
        tags.add("evaluation")

    tags.update(add_company_round_tags(round_type))
    tags.update(add_stage_tags(question_text, round_type))
    return sorted(normalize_token(tag) for tag in tags if normalize_token(tag))


def infer_difficulty(question_text: str, source_level: Optional[int], round_type: str) -> int:
    lowered = question_text.lower()
    score = {
        1: 1.4,
        2: 2.4,
        3: 3.3,
        4: 4.2,
    }.get(source_level, 2.7)

    if lowered.startswith(("what is", "what are", "name ", "define ")):
        score -= 0.8
    if "difference between" in lowered:
        score -= 0.4
    if any(keyword in lowered for keyword in SCENARIO_KEYWORDS):
        score += 0.8
    if any(keyword in lowered for keyword in ADVANCED_TECHNICAL_KEYWORDS):
        score += 0.6
    if "design " in lowered or "architect" in lowered or "framework" in lowered:
        score += 0.7
    if "billions" in lowered or "regulated industry" in lowered or "multi-tenant" in lowered:
        score += 0.5
    if round_type == "behavioral":
        score += 0.1
        if any(keyword in lowered for keyword in ("ambiguity", "conflict", "stakeholders", "non-technical", "ethics")):
            score += 0.5
        if any(keyword in lowered for keyword in ("what excites you", "what are your views")):
            score -= 0.3

    return max(1, min(5, round(score)))


def build_question_id(role_key: str, raw_id: object, index: int) -> str:
    if isinstance(raw_id, str) and raw_id.strip():
        return raw_id.strip()
    if isinstance(raw_id, int):
        return f"{role_key.upper()}_{raw_id:02d}"
    return f"{role_key.upper()}_{index:02d}"


def normalize_topic_question(question_text: str) -> str:
    lowered = normalize_question_text(question_text).lower()
    lowered = re.sub(r"[^\w\s]", "", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def topic_matches(question_text: str, rag_question: str) -> bool:
    source = normalize_topic_question(question_text)
    candidate = normalize_topic_question(rag_question)
    return source == candidate or source in candidate or candidate in source


def match_rag_topics(question_text: str, rag_topics: Dict[str, List[str]]) -> List[str]:
    matched: List[str] = []
    lowered = question_text.lower()

    for topic, topic_questions in rag_topics.items():
        if topic == "ai_engineer" and "ai engineer" in lowered:
            matched.append(topic)
            continue
        if topic == "agentic" and "agentic" in lowered:
            matched.append("agentic_ai")
            continue
        if topic == "ai_ml" and any(token in lowered for token in ("machine learning", "deep learning", "transformer")):
            matched.append(topic)
            continue
        if topic == "ai" and any(token in lowered for token in ("llm", "embedding", "hallucination", "rag", "fine-tuning")):
            matched.append(topic)
            continue
        if topic == "sql" and any(token in lowered for token in ("sql", "mysql", "database", "index")):
            matched.append(topic)
            continue
        if topic == "docker" and "docker" in lowered:
            matched.append(topic)
            continue
        if topic == "neo4j" and any(token in lowered for token in ("neo4j", "graph database", "cypher")):
            matched.append(topic)
            continue
        if any(topic_matches(question_text, rag_question) for rag_question in topic_questions):
            matched.append(topic)

    if is_behavioral_question(question_text):
        matched.extend(["behavioral", "cross_functional"])

    deduped = []
    for topic in matched:
        normalized = normalize_token(topic)
        if normalized and normalized not in deduped:
            deduped.append(normalized)
    return deduped


def build_record(
    role_key: str,
    source_file: Path,
    raw_question: dict,
    index: int,
    rag_topics: Dict[str, List[str]],
) -> ImportRecord:
    question_text = normalize_question_text(str(raw_question.get("question") or ""))
    if not question_text:
        raise ValueError("Question text is empty")

    source_level = raw_question.get("level")
    try:
        source_level = int(source_level) if source_level is not None else None
    except (TypeError, ValueError):
        source_level = None

    matched_topics = match_rag_topics(question_text, rag_topics)
    round_type = assign_round_type(question_text, matched_topics)
    difficulty = infer_difficulty(question_text, source_level, round_type)
    tags = infer_tags(question_text, role_key, matched_topics, round_type)

    return ImportRecord(
        question_id=build_question_id(role_key, raw_question.get("id"), index),
        question_text=question_text,
        round_type=round_type,
        difficulty=difficulty,
        tags=tags,
        job_profiles=[role_key],
        company=None,
        source_role=role_key,
        source_level=source_level,
        source_file=str(source_file),
    )


def load_records(role_filter: Optional[str] = None) -> List[ImportRecord]:
    rag_topics = parse_rag_markdown()
    files = canonical_role_files()
    records: List[ImportRecord] = []

    for role_key, path in files.items():
        if role_filter and role_key != normalize_role_key(role_filter):
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        for index, raw_question in enumerate(payload.get("questions", []), start=1):
            records.append(build_record(role_key, path, raw_question, index, rag_topics))
    return records


def validate_records(records: Sequence[ImportRecord]) -> Dict[str, List[str]]:
    errors: Dict[str, List[str]] = defaultdict(list)
    seen_ids = set()
    seen_texts: Dict[str, List[str]] = defaultdict(list)

    for record in records:
        if record.question_id in seen_ids:
            errors["duplicate_ids"].append(record.question_id)
        seen_ids.add(record.question_id)

        if record.round_type not in {"technical_theory", "behavioral"}:
            errors["invalid_round_type"].append(record.question_id)
        if record.difficulty not in {1, 2, 3, 4, 5}:
            errors["invalid_difficulty"].append(record.question_id)
        if not record.question_text:
            errors["blank_text"].append(record.question_id)

        normalized_text = normalize_topic_question(record.question_text)
        seen_texts[normalized_text].append(record.question_id)

    for question_ids in seen_texts.values():
        if len(question_ids) > 1:
            errors["duplicate_text_groups"].append(", ".join(question_ids))

    return dict(errors)


def summarize_records(records: Sequence[ImportRecord], validation_errors: Dict[str, List[str]], dry_run: bool) -> str:
    by_round = Counter(record.round_type for record in records)
    by_difficulty = Counter(record.difficulty for record in records)
    by_role = Counter(record.source_role for record in records)
    by_tag = Counter(tag for record in records for tag in record.tags)

    lines = [
        "DRY RUN - no DB writes" if dry_run else "IMPORT SUMMARY",
        f"Records: {len(records)}",
        "Round type distribution: " + ", ".join(f"{key}={value}" for key, value in sorted(by_round.items())),
        "Difficulty distribution: " + ", ".join(f"{key}={value}" for key, value in sorted(by_difficulty.items())),
        "Role distribution: " + ", ".join(f"{key}={value}" for key, value in sorted(by_role.items())),
        "Top tags: " + ", ".join(f"{tag}={count}" for tag, count in by_tag.most_common(20)),
    ]
    if validation_errors:
        lines.append("Validation issues:")
        for key, values in sorted(validation_errors.items()):
            preview = "; ".join(values[:10])
            suffix = " ..." if len(values) > 10 else ""
            lines.append(f"- {key}: {preview}{suffix}")
    else:
        lines.append("Validation issues: none")
    return "\n".join(lines)


def record_to_payload(record: ImportRecord) -> dict:
    return {
        "question_id": record.question_id,
        "question_text": record.question_text,
        "round_type": record.round_type,
        "difficulty": record.difficulty,
        "tags": record.tags,
        "job_profiles": record.job_profiles,
        "company": record.company,
    }


def upsert_records(records: Sequence[ImportRecord]) -> None:
    if not records:
        return
    payload = [record_to_payload(record) for record in records]
    stmt = insert(InterviewQuestion).values(payload)
    update_cols = {
        column.name: getattr(stmt.excluded, column.name)
        for column in InterviewQuestion.__table__.columns
        if column.name not in {"question_id", "created_at"}
    }

    InterviewQuestion.__table__.create(bind=leetcode_engine, checkfirst=True)
    with leetcode_engine.begin() as connection:
        connection.execute(stmt.on_conflict_do_update(index_elements=["question_id"], set_=update_cols))


def upsert_records_rest(records: Sequence[ImportRecord], batch_size: int = 100) -> None:
    if not SUPABASE_URL or not SUPABASE_WRITE_KEY:
        raise RuntimeError("SUPABASE_URL and a Supabase write-capable key are required for REST fallback")

    url = f"{SUPABASE_URL}/rest/v1/interview_questions?on_conflict=question_id"
    headers = {
        "apikey": SUPABASE_WRITE_KEY,
        "Authorization": f"Bearer {SUPABASE_WRITE_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }

    for start in range(0, len(records), batch_size):
        batch = records[start : start + batch_size]
        data = json.dumps([record_to_payload(record) for record in batch]).encode("utf-8")
        request = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=30) as response:
            response.read()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import non-LeetCode interview questions into Supabase.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and summarize import data without writing rows.")
    parser.add_argument("--role", help="Import a single normalized role key, for example ai_engineer.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not ROLE_QUESTION_DIR.exists():
        raise FileNotFoundError(f"Role question directory not found: {ROLE_QUESTION_DIR}")
    if not RAG_QUESTION_DIR.exists():
        raise FileNotFoundError(f"RAG question directory not found: {RAG_QUESTION_DIR}")

    records = load_records(role_filter=args.role)
    validation_errors = validate_records(records)
    summary = summarize_records(records, validation_errors, args.dry_run)

    if args.dry_run:
        print(summary)
        return

    if validation_errors:
        raise RuntimeError(f"Validation failed. Run with --dry-run first.\n{summary}")
    if leetcode_engine is None:
        upsert_records_rest(records)
    else:
        try:
            upsert_records(records)
        except Exception as exc:
            if "getaddrinfo failed" not in str(exc).lower():
                raise
            upsert_records_rest(records)
    print(summary)
    print("Import complete.")


if __name__ == "__main__":
    main()
