import csv
import os
import sys
import argparse
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Set

from dotenv import load_dotenv
from sqlalchemy.dialects.postgresql import insert

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.leetcode_database import LeetCodeBase, leetcode_engine
from backend.leetcode_models import CompanyLeetCodeQuestions, LeetCodeQuestion

load_dotenv(ROOT_DIR / ".env")

DEFAULT_DATASET_DIR = Path(r"C:\Users\JACKIV\OneDrive\Desktop\DATASET  INTERVIEW")
DATASET_DIR = Path(os.getenv("INTERVIEW_DATASET_DIR", str(DEFAULT_DATASET_DIR)))
ROSETTA_FILE = DATASET_DIR / "leetcode_rosetta_csv" / "full_dataset.csv"
COMPANIES = ("google", "amazon", "microsoft")
DEFAULT_TARGET_COUNT = int(os.getenv("LEETCODE_IMPORT_TARGET_COUNT", "90"))


def parse_percent(value: str) -> float:
    cleaned = (value or "").strip().replace("%", "")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def read_company_rows(company: str) -> Dict[str, dict]:
    path = DATASET_DIR / f"three-months-{company}.csv"
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = {}
        for row in csv.DictReader(handle):
            question_id = (row.get("ID") or "").strip()
            if question_id:
                rows[question_id] = row
        return rows


def common_question_ids(company_rows: Dict[str, Dict[str, dict]]) -> Set[str]:
    company_sets = [set(rows.keys()) for rows in company_rows.values()]
    return set.intersection(*company_sets) if company_sets else set()


def row_difficulty(row: dict) -> str:
    difficulty = (row.get("Difficulty") or "").strip().lower()
    return difficulty if difficulty in {"easy", "medium", "hard"} else "medium"


def average_frequency(question_id: str, company_rows: Dict[str, Dict[str, dict]]) -> float:
    scores = [
        parse_percent(rows[question_id].get("Frequency %"))
        for rows in company_rows.values()
        if question_id in rows
    ]
    return sum(scores) / len(scores) if scores else 0.0


def select_balanced_questions(
    common_ids: Iterable[str],
    company_rows: Dict[str, Dict[str, dict]],
    target_count: int,
) -> List[str]:
    by_difficulty = defaultdict(list)
    for question_id in common_ids:
        sample_row = next(rows[question_id] for rows in company_rows.values() if question_id in rows)
        by_difficulty[row_difficulty(sample_row)].append(question_id)

    for difficulty in by_difficulty:
        by_difficulty[difficulty].sort(
            key=lambda qid: average_frequency(qid, company_rows),
            reverse=True,
        )

    targets = {
        "easy": round(target_count * 0.25),
        "medium": round(target_count * 0.55),
        "hard": target_count - round(target_count * 0.25) - round(target_count * 0.55),
    }

    selected = []
    for difficulty in ("easy", "medium", "hard"):
        selected.extend(by_difficulty[difficulty][: targets[difficulty]])

    if len(selected) < target_count:
        already = set(selected)
        remaining = [qid for qid in common_ids if qid not in already]
        remaining.sort(key=lambda qid: average_frequency(qid, company_rows), reverse=True)
        selected.extend(remaining[: target_count - len(selected)])

    selected.sort(key=lambda qid: average_frequency(qid, company_rows), reverse=True)
    return selected[:target_count]


def read_rosetta_rows(selected_ids: Set[str]) -> Dict[str, dict]:
    found = {}
    with ROSETTA_FILE.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            question_id = (row.get("id") or row.get("ID") or "").strip()
            if question_id in selected_ids:
                found[question_id] = row
                if len(found) == len(selected_ids):
                    break
    return found


def upsert_leetcode_questions(connection, rows: Dict[str, dict], company_rows: Dict[str, Dict[str, dict]]):
    if not rows:
        return
    payload = []
    for question_id, row in rows.items():
        sample_company_row = next(
            (company_row_map[question_id] for company_row_map in company_rows.values() if question_id in company_row_map),
            {},
        )
        payload.append(
            {
                "question_id": question_id,
                "title": row.get("title") or sample_company_row.get("Title") or "",
                "difficulty": sample_company_row.get("Difficulty"),
                "content": row.get("content"),
                "followup": row.get("followup"),
                "python_code": row.get("python_code"),
                "analysis": row.get("analysis"),
                "annotated_code": row.get("annotated_code"),
                "test_cases": row.get("test_cases"),
                "source_file": str(ROSETTA_FILE),
            }
        )

    stmt = insert(LeetCodeQuestion).values(payload)
    update_cols = {
        column.name: getattr(stmt.excluded, column.name)
        for column in LeetCodeQuestion.__table__.columns
        if column.name not in {"question_id", "created_at"}
    }
    connection.execute(stmt.on_conflict_do_update(index_elements=["question_id"], set_=update_cols))


def upsert_company_mappings(connection, selected_ids: List[str], company_rows: Dict[str, Dict[str, dict]]):
    selected_set = set(selected_ids)
    payload = []
    for company, rows in company_rows.items():
        grouped = {"easy": [], "medium": [], "hard": []}
        ordered_ids = [qid for qid in selected_ids if qid in rows and qid in selected_set]
        for question_id in ordered_ids:
            grouped[row_difficulty(rows[question_id])].append(question_id)
        payload.append({"company": company, **grouped})

    stmt = insert(CompanyLeetCodeQuestions).values(payload)
    connection.execute(
        stmt.on_conflict_do_update(
            index_elements=["company"],
            set_={
                "easy": stmt.excluded.easy,
                "medium": stmt.excluded.medium,
                "hard": stmt.excluded.hard,
            },
        )
    )


def main():
    parser = argparse.ArgumentParser(description="Import selected LeetCode company questions into Supabase.")
    parser.add_argument("--dry-run", action="store_true", help="Validate selection without creating tables or writing DB rows.")
    args = parser.parse_args()

    if not ROSETTA_FILE.exists():
        raise FileNotFoundError(f"Rosetta file not found: {ROSETTA_FILE}")

    company_rows = {company: read_company_rows(company) for company in COMPANIES}
    common_ids = common_question_ids(company_rows)
    available_rosetta_rows = read_rosetta_rows(common_ids)
    available_common_ids = common_ids.intersection(available_rosetta_rows.keys())
    selected_ids = select_balanced_questions(available_common_ids, company_rows, DEFAULT_TARGET_COUNT)
    rosetta_rows = {question_id: available_rosetta_rows[question_id] for question_id in selected_ids if question_id in available_rosetta_rows}
    missing = sorted(set(selected_ids) - set(rosetta_rows))

    if args.dry_run:
        by_difficulty = defaultdict(int)
        for question_id in selected_ids:
            sample_row = next(rows[question_id] for rows in company_rows.values() if question_id in rows)
            by_difficulty[row_difficulty(sample_row)] += 1
        print("DRY RUN - no DB writes")
        print(f"Companies: {', '.join(COMPANIES)}")
        print(f"Common question IDs across all companies: {len(common_ids)}")
        print(f"Common IDs with Rosetta details: {len(available_common_ids)}")
        print(f"Selected IDs: {len(selected_ids)}")
        print(f"Selected by difficulty: easy={by_difficulty['easy']} medium={by_difficulty['medium']} hard={by_difficulty['hard']}")
        print(f"Matching full question rows in Rosetta: {len(rosetta_rows)}")
        print(f"Missing selected IDs in Rosetta: {len(missing)}")
        if selected_ids:
            print("Top selected IDs:", ", ".join(selected_ids[:20]))
        return

    if leetcode_engine is None:
        raise RuntimeError("SUPABASE_DATABASE_URL is not configured")

    LeetCodeBase.metadata.create_all(bind=leetcode_engine)
    with leetcode_engine.begin() as connection:
        upsert_leetcode_questions(connection, rosetta_rows, company_rows)
        upsert_company_mappings(connection, selected_ids, company_rows)

    print(f"Companies: {', '.join(COMPANIES)}")
    print(f"Common question IDs across all companies: {len(common_ids)}")
    print(f"Selected IDs: {len(selected_ids)}")
    print(f"Imported full question rows: {len(rosetta_rows)}")
    print(f"Missing selected IDs in Rosetta: {len(missing)}")
    if missing:
        print("Missing IDs:", ", ".join(missing[:20]))


if __name__ == "__main__":
    main()
