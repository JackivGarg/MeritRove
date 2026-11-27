"""Pure helpers for ordered company-round orchestration and context handoff."""

from __future__ import annotations

from statistics import mean
from typing import Any, Dict, Iterable, List, Optional


def topic_requires_dsa(topic: Optional[Dict[str, Any]]) -> bool:
    topic = topic or {}
    return bool(
        topic.get("dsa_workspace_required")
        or topic.get("round_type") in {"dsa", "leetcode"}
        or topic.get("round_mode") == "leetcode"
    )


def ordered_topics(question_file: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return the immutable interview order encoded in the prepared question file."""
    topics = list(question_file.get("topics") or [])
    if question_file.get("mode") != "company":
        return topics
    return sorted(
        topics,
        key=lambda item: int(item.get("round_order") or topics.index(item) + 1),
    )


def next_topic_index(question_file: Dict[str, Any], current_index: int) -> Optional[int]:
    topics = ordered_topics(question_file)
    candidate = max(0, int(current_index or 0)) + 1
    return candidate if candidate < len(topics) else None


def dsa_continuation(interview_type: str, question_file: Dict[str, Any], current_index: int) -> tuple[str, Optional[int]]:
    """The server, not the client, decides whether an ordered flow continues after DSA."""
    candidate = next_topic_index(question_file, current_index)
    if interview_type in {"hybrid", "company"} and candidate is not None:
        return "continue_normal", candidate
    return "end_interview", None


def _round_notes(
    evaluation_notes: Iterable[Dict[str, Any]],
    topic: Dict[str, Any],
) -> List[Dict[str, Any]]:
    round_key = topic.get("round_key")
    round_order = topic.get("round_order")
    topic_name = topic.get("topic") or topic.get("round_name")
    return [
        note
        for note in evaluation_notes or []
        if (
            (round_key and note.get("round_key") == round_key)
            or (round_order and note.get("round_order") == round_order)
            or (not round_key and not round_order and note.get("topic") == topic_name)
        )
    ]


def build_round_summary(
    question_file: Dict[str, Any],
    round_index: int,
    evaluation_notes: Iterable[Dict[str, Any]],
    *,
    dsa_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    topics = ordered_topics(question_file)
    if not topics or round_index < 0 or round_index >= len(topics):
        return {}
    topic = topics[round_index]
    notes = _round_notes(evaluation_notes, topic)
    scores = [float(note["score"]) for note in notes if isinstance(note.get("score"), (int, float))]
    dsa_context = dsa_context or {}
    summary: Dict[str, Any] = {
        "round_index": round_index,
        "round_order": topic.get("round_order") or round_index + 1,
        "round_key": topic.get("round_key") or topic.get("topic"),
        "round_name": topic.get("topic") or topic.get("round_name"),
        "round_type": topic.get("round_type") or "general",
        "evaluation_focus": topic.get("evaluation_focus") or "",
        "status": "completed",
        "answer_count": len(notes),
        "average_score": round(mean(scores), 2) if scores else None,
        "latest_reasoning": notes[-1].get("reasoning") if notes else "",
        "evidence": [
            {
                "score": note.get("score"),
                "reasoning": note.get("reasoning"),
                "question_difficulty": note.get("question_difficulty"),
            }
            for note in notes[-3:]
        ],
    }
    if topic_requires_dsa(topic):
        question = dsa_context.get("question") or {}
        execution = dsa_context.get("latest_execution_result") or {}
        summary["dsa"] = {
            "question_id": question.get("question_id"),
            "question_title": question.get("title"),
            "difficulty": question.get("difficulty") or dsa_context.get("selected_difficulty"),
            "language": dsa_context.get("current_language"),
            "final_status": execution.get("status"),
            "all_passed": execution.get("all_passed"),
            "code_revision": dsa_context.get("code_revision"),
        }
    return summary


def merge_round_summary(existing: Iterable[Dict[str, Any]], summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not summary:
        return list(existing or [])
    key = summary.get("round_key")
    merged = [item for item in existing or [] if item.get("round_key") != key]
    merged.append(summary)
    return sorted(merged, key=lambda item: int(item.get("round_order") or 0))


def build_company_context_packet(
    question_file: Dict[str, Any],
    current_round_index: int,
    round_summaries: Iterable[Dict[str, Any]],
) -> str:
    """Compact private prompt context shared across company rounds."""
    if question_file.get("mode") != "company":
        return ""
    topics = ordered_topics(question_file)
    active = topics[current_round_index] if 0 <= current_round_index < len(topics) else {}
    lines = [
        f"Company: {question_file.get('company_display_name') or question_file.get('company') or 'Company'}",
        f"Role: {question_file.get('role_label') or question_file.get('role_key') or 'General'}",
        f"Mandatory round order: {' -> '.join(str(item.get('topic') or item.get('round_name')) for item in topics)}",
        f"Active round: {active.get('topic') or active.get('round_name') or 'Unknown'}",
        f"Active round behavior: {active.get('interviewer_prompt') or 'Follow the configured company style and evaluation focus.'}",
        "Never skip, reorder, merge, or revisit completed rounds unless the runtime explicitly instructs it.",
    ]
    summaries = list(round_summaries or [])
    if summaries:
        lines.append("Completed round evidence (use for continuity; do not reveal scores):")
        for item in summaries[-4:]:
            lines.append(
                "- {name}: average={score}; latest signal={signal}".format(
                    name=item.get("round_name") or item.get("round_key"),
                    score=item.get("average_score") if item.get("average_score") is not None else "not scored",
                    signal=str(item.get("latest_reasoning") or item.get("dsa") or "captured")[:320],
                )
            )
    return "\n".join(lines)
