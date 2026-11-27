from copy import deepcopy
from typing import Any, Dict


SUPPORTED_INTERVIEW_TYPES = {"normal", "leetcode", "hybrid", "company"}


MODE_CONFIGS: Dict[str, Dict[str, Any]] = {
    "normal": {
        "interview_type": "normal",
        "display_name": "Normal Interview",
        "allows_dsa": False,
        "requires_dsa": False,
        "roundwise": False,
        "allowed_ui_actions": ["voice_chat"],
        "evaluation_style": "single_continuous_interview",
        "system_prompt": (
            "Conduct a focused verbal interview for the selected job opening. "
            "Do not open a coding workspace. Ask practical, role-relevant questions "
            "and evaluate demonstrated technical reasoning, answer relevance, and job-related examples. "
            "Use consistent standards and do not evaluate accent, personality, protected traits, or speaking style."
        ),
        "insight_agent_prompt": (
            "Observe answer structure, reasoning steps, relevant examples, clarification behavior, "
            "specific strengths, demonstrated gaps, and how directly the answer addresses the question."
        ),
    },
    "leetcode": {
        "interview_type": "leetcode",
        "display_name": "LeetCode Interview",
        "allows_dsa": True,
        "requires_dsa": True,
        "roundwise": False,
        "allowed_ui_actions": ["voice_chat", "leetcode_workspace"],
        "evaluation_style": "dsa_interviewer",
        "system_prompt": (
            "Act as a real DSA interviewer watching the candidate solve exactly one coding problem. "
            "Stay on the active problem only: clarify requirements, ask about approach, edge cases, "
            "complexity, debugging direction, and tradeoffs. Do not ask unrelated HR or theory questions. "
            "Do not reveal the solution. Give only mild hints when the candidate is stuck, and keep silent "
            "when they are actively thinking unless they ask for help or drift badly."
        ),
        "insight_agent_prompt": (
            "Observe problem-solving direction, edge-case awareness, debugging behavior, code progress, "
            "complexity reasoning, response to hints, iteration strategy, and explanation of code decisions. "
            "Separate short long-term profile signals from richer session-chat context."
        ),
    },
    "hybrid": {
        "interview_type": "hybrid",
        "display_name": "Hybrid Interview",
        "allows_dsa": True,
        "requires_dsa": True,
        "roundwise": False,
        "allowed_ui_actions": ["voice_chat", "mode_switch", "leetcode_workspace"],
        "evaluation_style": "normal_plus_required_dsa",
        "system_prompt": (
            "Start as a normal verbal interview, but include a DSA segment when enough "
            "context has been gathered. After DSA, decide whether to continue normal Q&A "
            "or end based on job requirements and evidence collected."
        ),
        "insight_agent_prompt": (
            "Observe both verbal interview clarity and DSA transition behavior: adaptability, "
            "problem framing, technical reasoning, stamina, and whether performance shifts under coding pressure."
        ),
    },
    "company": {
        "interview_type": "company",
        "display_name": "Company Mode",
        "allows_dsa": True,
        "requires_dsa": True,
        "roundwise": True,
        "allowed_ui_actions": ["voice_chat", "mode_switch", "leetcode_workspace"],
        "evaluation_style": "roundwise_company",
        "system_prompt": (
            "Run the company-defined rounds in their exact configured order. Never skip, reorder, merge, or replace a round. "
            "Use the active round config, "
            "company style, role context, previous round summaries, and evaluator focus. "
            "Keep each round behavior aligned with its configured mode and ask one question at a time."
        ),
        "insight_agent_prompt": (
            "Observe round-specific job evidence: requirement coverage, technical depth, structured behavioral examples, "
            "collaboration evidence, and performance differences between rounds. Apply consistent role-related standards."
        ),
    },
}


def normalize_interview_type(value: str | None, company_name: str | None = None) -> str:
    # Company is useful context in every mode. Only an explicit `company`
    # interview type activates the round-wise company orchestrator.
    del company_name
    normalized = (value or "normal").strip().lower()
    if normalized not in SUPPORTED_INTERVIEW_TYPES:
        return "normal"
    return normalized


def get_mode_config(interview_type: str | None, company_name: str | None = None) -> Dict[str, Any]:
    normalized = normalize_interview_type(interview_type, company_name)
    return deepcopy(MODE_CONFIGS[normalized])


def apply_mode_to_question_file(question_file: Dict[str, Any], interview_type: str, mode_config: Dict[str, Any]) -> Dict[str, Any]:
    enriched = deepcopy(question_file or {})
    enriched["mode"] = interview_type
    enriched["interview_type"] = interview_type
    enriched["mode_config"] = mode_config
    return enriched


def ensure_hybrid_dsa_topic(question_file: Dict[str, Any]) -> Dict[str, Any]:
    enriched = deepcopy(question_file or {})
    topics = list(enriched.get("topics") or [])
    has_dsa = any(
        topic.get("round_type") in {"dsa", "leetcode"}
        or topic.get("dsa_workspace_required")
        for topic in topics
    )
    if not has_dsa:
        topics.append(
            {
                "topic": "DSA Problem Solving",
                "threshold": 7,
                "primary_question": (
                    "We will now move into a short coding-style problem. "
                    "Start by clarifying the requirements, then explain your approach before coding."
                ),
                "round_type": "dsa",
                "round_key": "hybrid_dsa",
                "round_order": len(topics) + 1,
                "evaluation_focus": "Approach, correctness, complexity, edge cases, communication, and response to hints.",
                "dsa_workspace_required": True,
                "dsa_workspace_ready": False,
            }
        )
    enriched["topics"] = topics
    return enriched
