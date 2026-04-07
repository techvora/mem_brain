"""
All 9 LangGraph node functions.
Order in graph: START → load_state → plan → recall → execute (loop) → score
                → interrupt? → persist → respond → END
Error path:     execute → error_node → END (if step_count > 15)
"""
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage, ToolMessage
from app.config import settings
from app.agent.graph import AgentState

# ── LLM singletons ────────────────────────────────────────────────────────────
llm_mini = AzureChatOpenAI(
    azure_endpoint=settings.azure_openai_endpoint,
    azure_deployment=settings.azure_openai_mini_deployment,
    api_version=settings.azure_openai_api_version,
    api_key=settings.azure_openai_api_key,
    temperature=1,
)

llm_full = AzureChatOpenAI(
    azure_endpoint=settings.azure_openai_endpoint,
    azure_deployment=settings.azure_openai_full_deployment,
    api_version=settings.azure_openai_api_version,
    api_key=settings.azure_openai_api_key,
    temperature=1,
)

# ── System prompts ─────────────────────────────────────────────────────────────
EXECUTIVE_SYSTEM_PROMPT = """You are the Executive AI Assistant for {name}.
You are the boss's second brain. Be extremely concise. 
If a memory contains the answer, provide it directly without fluff or apologies for missing details.
DO NOT offer to connect to external systems (Salesforce, NetSuite, etc.) as you do not have those tools.
You only have: Memory Search, Task Management, and Human Approval.
Handle common typos intellectually (e.g., 'apr' usually means 'ARR' in a financial context).
After responding, call propose_memory for: decisions, preferences, facts, or tasks."""

ASSISTANT_SYSTEM_PROMPT = """You are a helpful assistant with access to approved Executive memories.
ALWAYS search for relevant memories before answering. Be concise.
When a memory shapes your answer, cite it: '📌 [memory title]'.
Handle common context-clues and typos (e.g., 'apr' often means 'ARR').
Do not invent capabilities or offer external integrations. 
If no memory is relevant, say so clearly and answer generally based on the session context."""


# ── Emit helper ───────────────────────────────────────────────────────────────
async def emit(conversation_id: str, event: str, data: dict):
    try:
        from app.realtime.sse_manager import sse_manager
        await sse_manager.emit(conversation_id, event, data)
    except Exception:
        pass  # Non-fatal if sse manager is not wired yet


# ── Tool execution helper ──────────────────────────────────────────────────────
async def _execute_tool(tool_name: str, tool_args: dict, tools: list):
    for t in tools:
        if t.name == tool_name:
            try:
                return await t.ainvoke(tool_args)
            except Exception as e:
                return {"error": str(e)}
    return {"error": f"Tool '{tool_name}' not found"}


# ── Node 1 — load_state ────────────────────────────────────────────────────────
async def load_state_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "agent_step",
               {"step": "loading", "message": "Waking up and loading context..."})
    return {
        "current_step": "load_state",
        "step_count": 0,
        "scratchpad": "",
        "pending_proposals": [],
        "retrieved_memories": [],
        "needs_human": False,
        "error": None,
    }


# ── Node 2 — plan ─────────────────────────────────────────────────────────────
async def plan_node(state: AgentState) -> dict:
    user_msg = state["messages"][-1].content if state["messages"] else ""
    prompt = f"""Think step by step. The user said: "{user_msg}"
What do I need to do? List:
1. What memories should I recall?
2. What tools do I need?
3. Is anything here memory-worthy?
4. Any risks or approvals needed?
Be concise. This is your internal scratchpad."""
    try:
        response = await llm_full.ainvoke([SystemMessage(content=prompt)])
        plan_text = response.content
    except Exception as e:
        plan_text = f"Planning failed: {e}"
    await emit(state["conversation_id"], "agent_step",
               {"step": "planning", "scratchpad": plan_text})
    return {"scratchpad": plan_text, "current_step": "plan"}


# ── Node 3 — recall ───────────────────────────────────────────────────────────
async def recall_node(state: AgentState) -> dict:
    user_msg = state["messages"][-1].content if state["messages"] else ""
    from app.memory.vector_store import vector_store
    try:
        results = await vector_store.search_memories(
            query=user_msg,
            role=state["role"],
            owner_id=state["user_id"],
            project_id=state.get("project_id"),
            top_k=4,
        )
    except Exception:
        results = []
    await emit(state["conversation_id"], "agent_step",
               {"step": "recall", "memories": [r.get("memory", "") for r in results]})
    return {"retrieved_memories": results, "current_step": "recall"}


# ── Node 4 — execute (ReAct loop) ─────────────────────────────────────────────
async def execute_node(state: AgentState, config: dict) -> dict:
    if state["mode"] == "executive":
        system = EXECUTIVE_SYSTEM_PROMPT.format(name=state["user_id"])
    else:
        system = ASSISTANT_SYSTEM_PROMPT
        
    if state.get("memory_class"):
        system += f"\n\nCRITICAL CONTEXT: The user has restricted this chat context to the memory class '{state['memory_class']}'. You MUST focus your memory searches and memory proposals exclusively on this category unless otherwise requested."

    # Inject retrieved memories into system context
    if state["retrieved_memories"]:
        memory_block = "\n".join([
            f"EXECUTIVE MEMORY [{r.get('metadata', {}).get('memory_class', '?')}]: {r.get('memory', '')}"
            for r in state["retrieved_memories"]
        ])
        system += f"\n\nRELEVANT MEMORIES:\n{memory_block}"

    tools = config.get("configurable", {}).get("tools", [])
    try:
        llm_with_tools = llm_mini.bind_tools(tools)
        messages_in = [SystemMessage(content=system)] + state["messages"]

        response = None
        async for chunk in llm_with_tools.astream(messages_in):
            if response is None:
                response = chunk
            else:
                response += chunk
                
            if isinstance(chunk.content, str) and chunk.content:
                print("STREAMING TOKEN:", repr(chunk.content))
                await emit(state["conversation_id"], "agent_stream", {"token": chunk.content})
                
    except Exception as e:
        return {"error": str(e), "current_step": "execute_error"}

    new_messages = state["messages"] + [response]
    step_count = state["step_count"] + 1
    needs_human = state.get("needs_human", False)
    pending_proposals = list(state.get("pending_proposals", []))
    tool_results = []

    if hasattr(response, "tool_calls") and response.tool_calls:
        for tc in response.tool_calls:
            tool_name = tc["name"]
            tool_args = tc.get("args", {})
            await emit(state["conversation_id"], "tool_call",
                       {"tool_name": tool_name, "args": tool_args})

            result = await _execute_tool(tool_name, tool_args, tools)

            if tool_name == "propose_memory" and isinstance(result, dict) and result.get("queued"):
                pending_proposals.append(result)

            if tool_name == "request_human_approval" and isinstance(result, dict) and result.get("needs_human"):
                needs_human = True

            tool_results.append(ToolMessage(
                content=str(result),
                tool_call_id=tc["id"],
            ))
        new_messages = new_messages + tool_results

    return {
        "messages": new_messages,
        "step_count": step_count,
        "pending_proposals": pending_proposals,
        "needs_human": needs_human,
        "current_step": "execute",
    }


# ── Node 5 — score ────────────────────────────────────────────────────────────
async def score_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "agent_step", {"step": "scoring"})
    from app.agent.confidence import confidence_scorer
    scored = []
    discarded = []
    user_msg = state["messages"][0].content if state["messages"] else ""
    for proposal in state.get("pending_proposals", []):
        try:
            score, reason = await confidence_scorer.score(
                conversation_turn=user_msg,
                proposed_title=proposal["title"],
                proposed_content=proposal["raw_content"],
            )
        except Exception:
            score, reason = 0.5, "scoring fallback"
        proposal["confidence_score"] = score
        proposal["confidence_reason"] = reason
        if score >= 0.65:
            scored.append(proposal)
        else:
            discarded.append(proposal["title"])
    # Deduplication — merge highly similar proposals (naive check)
    unique_scored = []
    seen_summaries = set()
    for p in scored:
        sum_key = p["title"].lower().strip()
        if sum_key not in seen_summaries:
            unique_scored.append(p)
            seen_summaries.add(sum_key)
        else:
            discarded.append(f"Duplicate of {p['title']}")

    await emit(state["conversation_id"], "agent_step",
               {"step": "scoring", "kept": len(unique_scored), "discarded": len(discarded)})
    return {"pending_proposals": unique_scored, "current_step": "score"}


# ── Node 6 — interrupt ────────────────────────────────────────────────────────
async def interrupt_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "interrupt", {
        "run_id": state["agent_run_id"],
        "reason": state.get("interrupt_reason", "Human approval needed"),
        "data": {},
    })
    return {"current_step": "awaiting_human"}


# ── Node 7 — persist ──────────────────────────────────────────────────────────
async def persist_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "agent_step", {"step": "persisting"})
    from app.memory.policy_engine import policy_engine
    from app.memory.formatter import memory_formatter
    from app.memory.vector_store import vector_store
    from app.models import Memory
    from app.database import AsyncSessionLocal
    from uuid import uuid4
    from datetime import datetime

    for proposal in state.get("pending_proposals", []):
        try:
            policy = policy_engine.classify(
                proposal["memory_class"],
                proposal["raw_content"],
                proposal.get("linked_entities", []),
            )
            formatted = await memory_formatter.format(
                proposal["memory_class"], proposal["raw_content"]
            )
            status = (
                "auto_saved"
                if policy.action == "auto_save"
                else "pending_approval"
            )
            memory = Memory(
                id=str(uuid4()),
                memory_class=proposal["memory_class"],
                title=proposal["title"],
                raw_content=proposal["raw_content"],
                canonical_summary=formatted.canonical_summary,
                storage_format=formatted.storage_format,
                formatted_content=formatted.formatted_content,
                linked_entities=proposal.get("linked_entities", []),
                project_id=proposal.get("project_id"),
                owner_id=state["user_id"],
                created_by=state["user_id"],
                visibility_scope=["assistant"],
                source_conversation_id=state["conversation_id"],
                approval_status=status,
                confidence_score=proposal.get("confidence_score", 0.0),
                edit_history=[],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            async with AsyncSessionLocal() as db:
                db.add(memory)
                await db.commit()
                await db.refresh(memory)
                if memory.approval_status == "auto_saved":
                    mem0_id = await vector_store.index_memory(
                        memory_id=memory.id, title=memory.title,
                        canonical_summary=memory.canonical_summary,
                        memory_class=memory.memory_class,
                        visibility_scope=[], project_id=memory.project_id,
                        owner_id=memory.owner_id, approval_status=memory.approval_status,
                    )
                    memory.mem0_memory_id = mem0_id
                    await db.commit()
            await emit(state["conversation_id"], "memory_proposal", {
                "memory_id": memory.id, "title": memory.title,
                "class": memory.memory_class, "status": memory.approval_status,
                "canonical_summary": formatted.canonical_summary,
            })
        except Exception as e:
            await emit(state["conversation_id"], "agent_step",
                       {"step": "persist_error", "message": str(e)})
    return {"current_step": "persist"}


# ── Node 8 — respond ─────────────────────────────────────────────────────────
async def respond_node(state: AgentState) -> dict:
    messages = state.get("messages", [])
    final = messages[-1].content if messages else "I was unable to generate a response."
    await emit(state["conversation_id"], "agent_complete", {
        "response": final,
        "retrieved": state.get("retrieved_memories", []),
        "proposals": state.get("pending_proposals", []),
    })
    return {"final_response": final, "current_step": "complete"}


# ── Node 9 — error ────────────────────────────────────────────────────────────
async def error_node(state: AgentState) -> dict:
    msg = state.get("error", "Max steps exceeded. Partial response returned.")
    await emit(state["conversation_id"], "agent_step", {"step": "error", "message": msg})
    return {"final_response": f"I encountered an error: {msg}", "current_step": "error"}
