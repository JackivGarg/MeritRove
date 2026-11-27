"""Conservative comparisons of like-for-like, grounded interview evidence."""
from collections import defaultdict
from statistics import mean
import math

RUBRIC_VERSION = "adaptive-verbal-v1"


def evidence_profile(notes: list[dict]) -> list[dict]:
    rows = []
    for note in notes:
        score = note.get("score")
        if not note.get("evidence_grounded") or note.get("assessment") != "assessed":
            continue
        if not isinstance(score, (float, int)) or isinstance(score, bool) or not math.isfinite(score):
            continue
        if note.get("difficulty") == "stretch":
            continue
        rows.append({"topic": note.get("topic"), "difficulty": note.get("difficulty"),
            "assistance": note.get("assistance"), "evidence_ref": note.get("evidence_ref"),
            "score": score, "rubric_version": RUBRIC_VERSION})
    return rows


def compare_progress(current: list[dict], previous_reports: list[dict]) -> dict:
    def groups(rows):
        grouped = defaultdict(list)
        for row in rows:
            key = (str(row.get("topic") or "").strip().casefold(), row.get("difficulty"), row.get("assistance"), row.get("rubric_version"))
            if key[0] and key[3] == RUBRIC_VERSION:
                grouped[key].append(row)
        return grouped
    current_groups = groups(current)
    comparisons = []
    for previous in previous_reports:
        if (previous.get("report") or {}).get("report_status") != "ready":
            continue
        prior_groups = groups((previous.get("report") or {}).get("evidence_profile") or [])
        for key, rows in current_groups.items():
            prior = prior_groups.get(key) or []
            if len(rows) < 2 or len(prior) < 2 or any(c.get("topic") == key[0] for c in comparisons):
                continue
            comparisons.append({"topic": key[0], "difficulty": key[1], "assistance": key[2],
                "previous_session_id": previous.get("session_id"), "previous_date": previous.get("created_at"),
                "previous_average": round(mean(r["score"] for r in prior), 1),
                "current_average": round(mean(r["score"] for r in rows), 1),
                "current_refs": [r["evidence_ref"] for r in rows], "sample_count": len(rows),
                "limitations": "Small practice sample; provisional evidence, not a hiring-readiness or ability trend."})
    return {"comparisons": comparisons, "status": "comparable_evidence" if comparisons else "insufficient_comparable_evidence",
        "summary": "Matched topic, difficulty, assistance and rubric; small-sample comparison only." if comparisons else "Not enough comparable evidence yet. Repeat the same topic and difficulty to build a useful baseline."}
