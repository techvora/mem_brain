from typing import TypedDict, Optional
from contextlib import asynccontextmanager
from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
import os

CHECKPOINT_DB = os.path.join(os.path.dirname(__file__), "../../agent_checkpoints.db")


class AgentState(TypedDict):
    messages: list                   # full conversation history (LangChain message format)
    user_id: str
    role: str
    project_id: Optional[str]
    memory_class: Optional[str]
    conversation_id: str
    agent_run_id: str
    mode: str                        # "executive" | "assistant"
    scratchpad: str
    retrieved_memories: list
    pending_proposals: list          # list of raw proposal dicts from propose_memory tool
    current_step: str
    step_count: int
    needs_human: bool
    interrupt_reason: Optional[str]
    final_response: Optional[str]
    error: Optional[str]


def should_continue_executing(state: AgentState) -> str:
    """Conditional edge: after execute_node, decide what runs next."""
    if state.get("error"):
        return "error_node"
    if state.get("needs_human"):
        return "score_node"
    messages = state.get("messages", [])
    if messages and type(messages[-1]).__name__ == "ToolMessage":
        if state.get("step_count", 0) >= 15:
            return "error_node"
        return "execute_node"
    return "score_node"


def should_interrupt(state: AgentState) -> str:
    if state.get("needs_human"):
        return "interrupt_node"
    return "persist_node"


def build_graph(checkpointer):
    from app.agent.nodes import (
        load_state_node, plan_node, recall_node, execute_node,
        score_node, interrupt_node, persist_node, respond_node, error_node,
    )
    builder = StateGraph(AgentState)
    builder.add_node("load_state_node", load_state_node)
    builder.add_node("plan_node", plan_node)
    builder.add_node("recall_node", recall_node)
    builder.add_node("execute_node", execute_node)
    builder.add_node("score_node", score_node)
    builder.add_node("interrupt_node", interrupt_node)
    builder.add_node("persist_node", persist_node)
    builder.add_node("respond_node", respond_node)
    builder.add_node("error_node", error_node)

    builder.add_edge(START, "load_state_node")
    builder.add_edge("load_state_node", "plan_node")
    builder.add_edge("plan_node", "recall_node")
    builder.add_edge("recall_node", "execute_node")
    builder.add_conditional_edges("execute_node", should_continue_executing, {
        "execute_node": "execute_node",
        "score_node": "score_node",
        "error_node": "error_node",
    })
    builder.add_conditional_edges("score_node", should_interrupt, {
        "interrupt_node": "interrupt_node",
        "persist_node": "persist_node",
    })
    builder.add_edge("interrupt_node", END)
    builder.add_edge("persist_node", "respond_node")
    builder.add_edge("respond_node", END)
    builder.add_edge("error_node", END)

    return builder.compile(checkpointer=checkpointer)


@asynccontextmanager
async def get_graph():
    async with AsyncSqliteSaver.from_conn_string(CHECKPOINT_DB) as checkpointer:
        yield build_graph(checkpointer)
