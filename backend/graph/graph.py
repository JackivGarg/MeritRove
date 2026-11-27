"""
Graph assembly — builds and compiles the LangGraph interview graph.

Live topology:
    START → select_flow → normal_flow → adaptive_interviewer → END
                        → dsa_flow → [greeting_setup] → planner → END

Normal/Hybrid verbal routing is AI-led. Hybrid/Company orchestration, speech,
checkpointing and persistence share a runtime; DSA decisions remain isolated.
The legacy builder below is retained for compatibility/comparison only.

Each invoke() call processes ONE turn.
The voice_handler loop calls invoke() once per turn.
"""

import logging
from typing import Any, Callable

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from backend.graph.state import InterviewState
from backend.graph.adaptive_interviewer import adaptive_interviewer_node, response_sink
from backend.graph.nodes import (
    greeting_setup_node,
    grader_node,
    router_node,
    question_gen_node,
    planner_node,
    end_node,
)
from backend.graph.edges import entry_router, route_after_router, route_after_planner
from backend.services.langfuse_observability import (
    langfuse_span,
    should_capture_langfuse_io,
    update_langfuse_observation,
)

logger = logging.getLogger("interviewer.graph")


def _topic_metadata(state: dict) -> dict[str, Any]:
    question_file = state.get("question_file") or {}
    topics = question_file.get("topics") or []
    topic_index = state.get("current_topic_index", 0) or 0
    topic = topics[topic_index] if isinstance(topics, list) and topic_index < len(topics) else {}
    return {
        "topic_index": topic_index,
        "topic_count": len(topics) if isinstance(topics, list) else 0,
        "topic": topic.get("topic"),
        "round_key": topic.get("round_key"),
        "round_type": topic.get("round_type"),
        "threshold": topic.get("threshold"),
        "company": question_file.get("company") or topic.get("company"),
        "mode": question_file.get("mode") or question_file.get("interview_type"),
    }


def _state_summary(state: dict) -> dict[str, Any]:
    messages = state.get("messages") or []
    summary = {
        "message_count": len(messages) if isinstance(messages, list) else 0,
        "route": state.get("route"),
        "current_topic_turn": state.get("current_topic_turn"),
        "current_topic_score": state.get("current_topic_score"),
        "is_complete": state.get("is_complete"),
        **_topic_metadata(state),
    }
    if should_capture_langfuse_io():
        summary["messages"] = messages
        summary["planner_instruction"] = state.get("planner_instruction")
        summary["grader_reasoning"] = state.get("grader_reasoning")
    return summary


def _output_summary(output: Any) -> Any:
    if not isinstance(output, dict):
        return output
    summary = {
        "route": output.get("route"),
        "current_topic_index": output.get("current_topic_index"),
        "current_topic_turn": output.get("current_topic_turn"),
        "current_topic_score": output.get("current_topic_score"),
        "is_complete": output.get("is_complete"),
    }
    if output.get("evaluation_notes"):
        summary["evaluation_notes"] = output.get("evaluation_notes")
    if output.get("messages"):
        messages = output.get("messages") or []
        summary["messages_added"] = len(messages) if isinstance(messages, list) else 0
        if should_capture_langfuse_io():
            summary["messages"] = messages
    if output.get("planner_instruction"):
        summary["planner_instruction_chars"] = len(str(output.get("planner_instruction")))
        if should_capture_langfuse_io():
            summary["planner_instruction"] = output.get("planner_instruction")
    if output.get("grader_reasoning"):
        summary["grader_reasoning"] = output.get("grader_reasoning")
    return {key: value for key, value in summary.items() if value is not None}


def _trace_node(name: str, node_fn: Callable[[dict], dict]) -> Callable[[dict], dict]:
    def traced_node(state: dict) -> dict:
        metadata = {"kind": "langgraph_node", "node": name, **_topic_metadata(state)}
        with langfuse_span(
            f"node:{name}",
            input=_state_summary(state),
            metadata=metadata,
            tags=["interviewer", "langgraph", "agent-node", f"node_{name}"],
        ) as span:
            result = node_fn(state)
            update_langfuse_observation(
                span,
                output=_output_summary(result),
                metadata={**metadata, **_output_summary(result)},
            )
            return result

    traced_node.__name__ = f"traced_{name}_node"
    return traced_node


def _trace_edge(name: str, edge_fn: Callable[[dict], str]) -> Callable[[dict], str]:
    def traced_edge(state: dict) -> str:
        metadata = {"kind": "langgraph_edge", "edge": name, **_topic_metadata(state)}
        with langfuse_span(
            f"edge:{name}",
            input=_state_summary(state),
            metadata=metadata,
            tags=["interviewer", "langgraph", "agent-edge", f"edge_{name}"],
        ) as span:
            decision = edge_fn(state)
            update_langfuse_observation(
                span,
                output={"decision": decision},
                metadata={**metadata, "decision": decision},
            )
            return decision

    traced_edge.__name__ = f"traced_{name}_edge"
    return traced_edge


def build_legacy_interview_graph():
    """Offline legacy comparison; NOT used by the live interview singleton."""

    graph = StateGraph(InterviewState)

    # ── Register nodes ────────────────────────────────────────
    graph.add_node("greeting_setup", _trace_node("greeting_setup", greeting_setup_node))
    graph.add_node("grader", _trace_node("grader", grader_node))
    graph.add_node("router", _trace_node("router", router_node))
    graph.add_node("question_gen", _trace_node("question_gen", question_gen_node))
    graph.add_node("planner", _trace_node("planner", planner_node))
    graph.add_node("end_node", _trace_node("end_node", end_node))

    # ── Entry: greeting vs grading ────────────────────────────
    graph.add_conditional_edges(START, _trace_edge("entry_router", entry_router), {
        "greeting": "greeting_setup",
        "grading": "grader",
        "planner_direct": "planner",
    })

    # ── Greeting flow ─────────────────────────────────────────
    graph.add_edge("greeting_setup", "planner")

    # ── Grading flow ──────────────────────────────────────────
    graph.add_edge("grader", "router")
    graph.add_conditional_edges("router", _trace_edge("route_after_router", route_after_router), {
        "question_gen": "question_gen",
        "planner_next": "planner",
        "planner_end": "planner",
    })

    # ── QuestionGen → Planner ─────────────────────────────────
    graph.add_edge("question_gen", "planner")

    # ── After Planner: end or continue ────────────────────────
    graph.add_conditional_edges("planner", _trace_edge("route_after_planner", route_after_planner), {
        "end_node": "end_node",
        "__end__": END,
    })
    graph.add_edge("end_node", END)

    # ── Compile with MemorySaver for thread_id-based state persistence ──
    checkpointer = MemorySaver()
    compiled = graph.compile(checkpointer=checkpointer)

    logger.info("[Graph] Interview graph compiled successfully (4-node pipeline).")
    return compiled


def build_normal_interview_graph():
    """Independently inspectable verbal flow, checkpointed by its parent runtime."""
    normal = StateGraph(InterviewState)
    normal.add_node("adaptive_interviewer", _trace_node("adaptive_interviewer", adaptive_interviewer_node))
    normal.add_edge(START, "adaptive_interviewer")
    normal.add_edge("adaptive_interviewer", END)
    return normal.compile(checkpointer=False)


def build_dsa_interview_graph():
    """Independently inspectable DSA planner/tool/silence flow."""
    dsa = StateGraph(InterviewState)
    dsa.add_node("greeting_setup", _trace_node("greeting_setup", greeting_setup_node))
    dsa.add_node("planner", _trace_node("planner", planner_node))
    dsa.add_conditional_edges(START, lambda s: "planner" if s.get("messages") or s.get("force_planner_only") else "greeting_setup")
    dsa.add_edge("greeting_setup", "planner")
    dsa.add_edge("planner", END)
    return dsa.compile(checkpointer=False)


def build_interview_graph():
    """Shared checkpoint/runtime, separate verbal and DSA decision subgraphs."""

    graph = StateGraph(InterviewState)
    def flow_delta(compiled):
        def invoke_flow(state: dict) -> dict:
            result = compiled.invoke(state)
            # A compiled subgraph returns its full state; the parent's append
            # reducers must receive ONLY additions, never its input history.
            for key in ("messages", "evaluation_notes"):
                result[key] = (result.get(key) or [])[len(state.get(key) or []):]
            return result
        return invoke_flow

    graph.add_node("normal_flow", flow_delta(build_normal_interview_graph()))
    graph.add_node("dsa_flow", flow_delta(build_dsa_interview_graph()))

    def select_flow(state: dict) -> str:
        mode = (state.get("mode_config") or {}).get("interview_type") or (state.get("question_file") or {}).get("mode")
        active = state.get("dsa_phase") in {"pre_coding", "coding", "post_submit"}
        return "dsa_flow" if mode == "leetcode" or active else "normal_flow"

    graph.add_conditional_edges(START, _trace_edge("select_flow", select_flow))
    graph.add_edge("normal_flow", END)
    graph.add_edge("dsa_flow", END)
    return graph.compile(checkpointer=MemorySaver())


# Module-level singleton — imported by voice_handler and main
interview_graph = build_interview_graph()


def seed_interview_graph(state: dict, config: dict) -> None:
    """Seed a NEW runtime thread from an accepted handoff/reconnect snapshot."""
    interview_graph.update_state(config, state)


def warm_interview_runtime() -> None:
    """Move tracing initialization out of the first spoken turn."""
    with langfuse_span("interview-runtime-ready", input={"warmup": True}):
        pass


def invoke_interview_graph(
    input_state: dict,
    config: dict | None = None,
    *,
    trace_metadata: dict[str, Any] | None = None,
    on_response_delta: Callable[[str], None] | None = None,
) -> dict:
    trace_metadata = trace_metadata or {}
    configurable = (config or {}).get("configurable") or {}
    thread_id = trace_metadata.get("thread_id") or configurable.get("thread_id")
    metadata = {
        "kind": "langgraph_turn",
        "thread_id": thread_id,
        **trace_metadata,
        **_topic_metadata(input_state),
    }
    candidate_id = trace_metadata.get("candidate_id")
    session_id = trace_metadata.get("langfuse_session_id") or trace_metadata.get("interview_session_id") or thread_id
    trace_name = f"interview-turn-{trace_metadata.get('langfuse_session_started_at', 'unknown-time')}"
    with langfuse_span(
        "interview-turn",
        input=_state_summary(input_state),
        metadata=metadata,
        tags=["interviewer", "langgraph", "interview-turn"],
        user_id=str(candidate_id) if candidate_id else None,
        session_id=str(session_id) if session_id else None,
        trace_name=trace_name,
    ) as span:
        token = response_sink.set(on_response_delta)
        try:
            result = interview_graph.invoke(input_state, config)
        finally:
            response_sink.reset(token)
        update_langfuse_observation(
            span,
            output=_state_summary(result),
            metadata={**metadata, **_state_summary(result)},
        )
        return result
