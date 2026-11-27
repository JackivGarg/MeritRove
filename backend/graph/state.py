"""
InterviewState — the single source of truth for an interview session.

Fields with `Annotated[list, operator.add]` use a reducer so that
new items are **appended** to the checkpoint rather than replacing it.
Scalar fields (int, bool, str, dict) are simply overwritten on each update.
"""

import operator
from typing import TypedDict, List, Optional, Annotated


class InterviewState(TypedDict):
    # ── Accumulating lists (reducer = concatenation) ──────────────
    messages: Annotated[List[dict], operator.add]
    """Full conversation: [{"role": "user"|"model", "content": "..."}]"""

    evaluation_notes: Annotated[List[dict], operator.add]
    """Per-turn scores: [{"topic": str, "score": int, "reasoning": str}]"""

    # ── Static context (set once at session start) ────────────────
    resume_profile: dict
    """Extracted from PDF: {name, skills[], experience_years, past_roles[], education}"""

    question_file: dict
    """Generated question plan: {topics: [{topic, threshold, primary_question}]}"""

    mode_config: dict
    """Runtime mode profile: normal | leetcode | hybrid | company."""

    candidate_memory: dict
    """Previous interview signals for personalization."""

    round_summaries: List[dict]

    resume_review: dict
    topic_coverage: dict
    conversation_summary: str
    verbal_elapsed_seconds: float
    interview_preferences: dict
    delivery_observations: List[dict]
    round_started_message_index: int
    interview_brief: dict
    conversation_ledger: dict
    time_budget: dict
    state_revision: int
    connection_id: str
    """Compact completed-round evidence carried into later company rounds."""

    dsa_phase: Optional[str]
    """idle | pre_coding | coding | post_submit | complete when a DSA segment is active."""

    interview_phase: str
    """normal | dsa | complete for the overall live interview state."""

    dsa_helper_context: dict
    """Private DSA helper signals for the planner. Never shown verbatim to candidate."""

    planner_event: dict
    """Typed trigger for the planner: candidate_turn, observer_intervention, or execution_feedback."""

    planner_action: str
    """Explicit planner outcome: speak or silent."""

    planner_response: str
    """Only the newly generated candidate-facing response; empty when planner_action is silent."""

    planner_decision: dict
    """Private structured decision, including optional on-demand DSA tool use."""

    force_planner_only: bool
    """Bypass grading for runtime-owned DSA events and ordered round transitions."""

    dsa_prep_exchange_count: int
    """Candidate clarifying exchanges before the coding workspace opens."""

    last_planner_spoke_at: Optional[float]
    """Unix timestamp used by the runtime to throttle unprompted DSA hints."""

    job_details: dict
    """Job posting info: {title, description, skills_required, questions_to_ask}"""

    candidate_name: str
    """Candidate's display name for the greeting."""

    # ── Mutable scalars (overwritten each turn) ───────────────────
    current_topic_index: int
    """Which topic block we're on (0-based)."""

    current_topic_turn: int
    """Turns on the active topic, diagnostic only; never a forced transition limit."""

    current_topic_score: Optional[float]
    """Grader's score for the latest answer (0-10)."""

    grader_reasoning: str
    """Grader's one-sentence explanation of the score."""

    planner_instruction: str
    """Instruction string from router/question_gen/greeting_setup → consumed by planner."""

    is_complete: bool
    """True after the end_node fires."""

    next_action: Optional[str]
    """Hybrid/company post-segment decision: continue_normal | end_interview | None."""

    route: Optional[str]
    """Router decision: 'same_topic' | 'next_topic' | 'end' | None"""
