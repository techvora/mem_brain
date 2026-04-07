# Phase 05 — LangGraph Agent: Full Agentic Loop, All Nodes, Tools, Chat Routes

## Read first
Read CLAUDE.md and STATUS.md. Phases 01–04 must be DONE.
This is the most complex phase. Take your time. Build each node, test it, then wire.

## What this phase builds
- AgentState TypedDict
- LangGraph StateGraph with all 9 nodes
- All agent tools (propose_memory, recall_memories, check_open_tasks, etc.)
- SQLite checkpointer for resumable runs
- Executive agent mode + Assistant agent mode
- POST /chat/executive and POST /chat/assistant routes
- POST /agent/resume/{run_id}

---

## Task 1 — agent/tools.py

File: /backend/app/agent/tools.py

Define all tools as async functions decorated with @tool from langchain_core.tools.
Each tool receives the agent's current state context via a closure (pass user context at graph compile time using RunnableConfig).

```python
from langchain_core.tools import tool
from typing import Optional

# Note: these tools will be initialized with user context
# (user_id, role, project_id) via a factory function at runtime

def create_tools(user_id: str, role: str, project_id: Optional[str], db_session, run_id: str):
    """Factory — creates tool set bound to the current user's context."""

    @tool
    async def propose_memory(
        memory_class: str,
        title: str,
        raw_content: str,
        linked_entities: list = [],
        project_id_override: str = None
    ) -> dict:
        """Propose a memory to be saved. The agent calls this when something is worth remembering."""
        return {
            "queued": True,
            "title": title,
            "memory_class": memory_class,
            "raw_content": raw_content,
            "linked_entities": linked_entities,
            "project_id": project_id_override or project_id,
        }

    @tool
    async def recall_memories(query: str, top_k: int = 5) -> list:
        """Search the Executive's memory store for relevant context."""
        from app.memory.vector_store import vector_store
        results = await vector_store.search_memories(
            query=query,
            role=role,
            owner_id="alice_executive_id",  # always search Executive's memories
            project_id=project_id,
            top_k=top_k
        )
        return [
            {
                "title": r.get("metadata", {}).get("title", r.get("memory", "")),
                "class": r.get("metadata", {}).get("memory_class", "unknown"),
                "summary": r.get("memory", ""),
                "score": round(r.get("score", 0.0), 3)
            }
            for r in results
        ]

    @tool
    async def check_open_tasks(filter_project_id: str = None) -> list:
        """Return all open task-class memories for the current user scope."""
        from sqlalchemy import select
        from app.models import Memory
        q = select(Memory).where(
            Memory.memory_class == "task",
            Memory.is_deleted == False,
            Memory.approval_status.in_(["auto_saved", "approved"])
        )
        if filter_project_id:
            q = q.where(Memory.project_id == filter_project_id)
        result = await db_session.execute(q)
        tasks = result.scalars().all()
        return [{"id": t.id, "title": t.title, "summary": t.canonical_summary} for t in tasks]

    @tool
    async def mark_task_complete(memory_id: str) -> dict:
        """Mark a task memory as complete by soft-deleting it."""
        from app.memory.service import memory_service
        from app.memory.vector_store import vector_store
        memory = await memory_service.soft_delete_memory(db_session, memory_id, user_id)
        if memory and memory.mem0_memory_id:
            await vector_store.remove_memory(memory.mem0_memory_id)
        return {"success": True, "memory_id": memory_id}

    @tool
    async def request_human_approval(reason: str, context_data: dict = {}) -> dict:
        """Pause the agent and request human input before proceeding."""
        # This signals the graph to route to interrupt_node
        return {"needs_human": True, "reason": reason, "data": context_data}

    @tool
    async def search_project_context(query: str, search_project_id: str) -> list:
        """Search memories scoped to a specific project."""
        from app.memory.vector_store import vector_store
        return await vector_store.search_memories(
            query=query, role=role, owner_id="alice_executive_id",
            project_id=search_project_id, top_k=4
        )

    return [
        propose_memory,
        recall_memories,
        check_open_tasks,
        mark_task_complete,
        request_human_approval,
        search_project_context,
    ]
```

---

## Task 2 — agent/graph.py — AgentState and graph definition

File: /backend/app/agent/graph.py

```python
from typing import TypedDict, Optional, Annotated
from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from app.agent.nodes import (
    load_state_node, plan_node, recall_node, execute_node,
    score_node, interrupt_node, persist_node, respond_node, error_node
)

class AgentState(TypedDict):
    messages: list                  # full conversation history (LangChain message format)
    user_id: str
    role: str
    project_id: Optional[str]
    conversation_id: str
    agent_run_id: str
    mode: str                       # "executive" | "assistant"
    scratchpad: str
    retrieved_memories: list
    pending_proposals: list         # list of raw proposal dicts from propose_memory tool
    current_step: str
    step_count: int
    needs_human: bool
    interrupt_reason: Optional[str]
    final_response: Optional[str]
    error: Optional[str]

def should_continue_executing(state: AgentState) -> str:
    """Edge: after execute_node, decide next step."""
    if state.get("error"):
        return "error_node"
    if state.get("needs_human"):
        return "score_node"  # still score before interrupting
    # Check if last message is a tool_use message (still looping)
    messages = state.get("messages", [])
    if messages and hasattr(messages[-1], "tool_calls") and messages[-1].tool_calls:
        if state.get("step_count", 0) >= state.get("max_steps", 15):
            return "error_node"
        return "execute_node"
    return "score_node"

def should_interrupt(state: AgentState) -> str:
    if state.get("needs_human"):
        return "interrupt_node"
    return "persist_node"

def build_graph(checkpointer):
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

# Singleton checkpointer
import os
CHECKPOINT_DB = os.path.join(os.path.dirname(__file__), "../../../agent_checkpoints.db")

async def get_graph():
    checkpointer = AsyncSqliteSaver.from_conn_string(CHECKPOINT_DB)
    return build_graph(checkpointer)
```

---

## Task 3 — agent/nodes.py — All 9 node functions

File: /backend/app/agent/nodes.py

Implement each node as an async function: `async def node_name(state: AgentState) -> dict`
Each returns a partial state update dict.

### Emit helper (Socket.IO)
```python
from app.realtime.socket_manager import sio

async def emit(conversation_id: str, event: str, data: dict):
    await sio.emit(event, data, room=conversation_id)
```

### load_state_node
```python
async def load_state_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "agent_step",
               {"step": "loading", "message": "Waking up and loading context..."})
    return {"current_step": "load_state", "step_count": 0,
            "scratchpad": "", "pending_proposals": [],
            "retrieved_memories": [], "needs_human": False, "error": None}
```

### plan_node
Use gpt-5-mini (llm_full). Generates a scratchpad plan.
```python
async def plan_node(state: AgentState) -> dict:
    user_msg = state["messages"][-1].content if state["messages"] else ""
    prompt = f"""Think step by step. The user said: "{user_msg}"
What do I need to do? List:
1. What memories should I recall?
2. What tools do I need?
3. Is anything here memory-worthy?
4. Any risks or approvals needed?
Be concise. This is your internal scratchpad."""
    response = await llm_full.ainvoke([SystemMessage(content=prompt)])
    await emit(state["conversation_id"], "agent_step",
               {"step": "planning", "scratchpad": response.content})
    return {"scratchpad": response.content, "current_step": "plan"}
```

### recall_node
```python
async def recall_node(state: AgentState) -> dict:
    user_msg = state["messages"][-1].content if state["messages"] else ""
    from app.memory.vector_store import vector_store
    results = await vector_store.search_memories(
        query=user_msg, role=state["role"],
        owner_id=state["user_id"], project_id=state.get("project_id"), top_k=4
    )
    await emit(state["conversation_id"], "agent_step",
               {"step": "recall", "memories": [r.get("memory","") for r in results]})
    return {"retrieved_memories": results, "current_step": "recall"}
```

### execute_node
The ReAct loop. Binds tools to LLM and runs until stop_reason != "tool_calls".
```python
async def execute_node(state: AgentState) -> dict:
    # Build system prompt based on mode
    if state["mode"] == "executive":
        system = EXECUTIVE_SYSTEM_PROMPT.format(name=state["user_id"])
    else:
        system = ASSISTANT_SYSTEM_PROMPT

    # Inject retrieved memories into system context
    if state["retrieved_memories"]:
        memory_block = "\n".join([
            f"EXECUTIVE MEMORY [{r.get('metadata',{}).get('memory_class','?')}]: {r.get('memory','')}"
            for r in state["retrieved_memories"]
        ])
        system += f"\n\nRELEVANT MEMORIES:\n{memory_block}"

    # Bind tools (executive gets all, assistant gets recall_memories only)
    # Tools are created fresh per request via create_tools()
    tools = state.get("_tools", [])
    llm_with_tools = llm_mini.bind_tools(tools)

    messages = [SystemMessage(content=system)] + state["messages"]
    response = await llm_with_tools.ainvoke(messages)

    new_messages = state["messages"] + [response]
    step_count = state["step_count"] + 1
    needs_human = False

    # Process tool calls if any
    tool_results = []
    pending_proposals = list(state.get("pending_proposals", []))

    if hasattr(response, "tool_calls") and response.tool_calls:
        for tc in response.tool_calls:
            tool_name = tc["name"]
            tool_args = tc["args"]
            await emit(state["conversation_id"], "tool_call",
                       {"tool_name": tool_name, "args": tool_args})

            # Find and execute the tool
            result = await _execute_tool(tool_name, tool_args, tools)

            # Handle propose_memory — add to proposals list
            if tool_name == "propose_memory" and result.get("queued"):
                pending_proposals.append(result)
                await emit(state["conversation_id"], "memory_proposal",
                           {"title": result["title"], "class": result["memory_class"],
                            "status": "queued"})

            # Handle request_human_approval
            if tool_name == "request_human_approval" and result.get("needs_human"):
                needs_human = True

            from langchain_core.messages import ToolMessage
            tool_results.append(ToolMessage(
                content=str(result),
                tool_call_id=tc["id"]
            ))
        new_messages = new_messages + tool_results

    return {
        "messages": new_messages,
        "step_count": step_count,
        "pending_proposals": pending_proposals,
        "needs_human": needs_human,
        "current_step": "execute",
    }
```

### score_node
```python
async def score_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "agent_step", {"step": "scoring"})
    from app.agent.confidence import confidence_scorer
    scored = []
    discarded = []
    user_msg = state["messages"][0].content if state["messages"] else ""
    for proposal in state.get("pending_proposals", []):
        score, reason = await confidence_scorer.score(
            conversation_turn=user_msg,
            proposed_title=proposal["title"],
            proposed_content=proposal["raw_content"]
        )
        proposal["confidence_score"] = score
        proposal["confidence_reason"] = reason
        if score >= 0.65:
            scored.append(proposal)
        else:
            discarded.append(proposal["title"])
    await emit(state["conversation_id"], "agent_step",
               {"step": "scoring", "kept": len(scored), "discarded": len(discarded)})
    return {"pending_proposals": scored, "current_step": "score"}
```

### interrupt_node
```python
async def interrupt_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "interrupt",
               {"run_id": state["agent_run_id"],
                "reason": state.get("interrupt_reason", "Human approval needed"),
                "data": {}})
    # State is already checkpointed by LangGraph — just return
    return {"current_step": "awaiting_human"}
```

### persist_node
```python
async def persist_node(state: AgentState) -> dict:
    await emit(state["conversation_id"], "agent_step", {"step": "persisting"})
    from app.memory.service import memory_service
    from app.memory.vector_store import vector_store
    from app.memory.policy_engine import policy_engine
    from app.memory.formatter import memory_formatter

    saved = []
    for proposal in state.get("pending_proposals", []):
        policy = policy_engine.classify(
            proposal["memory_class"], proposal["raw_content"], proposal.get("linked_entities", [])
        )
        formatted = await memory_formatter.format(proposal["memory_class"], proposal["raw_content"])
        # Save via service (simplified — create directly for agent context)
        from app.models import Memory
        from uuid import uuid4
        from datetime import datetime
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
            visibility_scope=[],
            source_conversation_id=state["conversation_id"],
            created_by=state["user_id"],
            approval_status=policy.action.replace("auto_save", "auto_saved").replace("require_approval", "pending_approval"),
            confidence_score=proposal.get("confidence_score", 0.0),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        # db session — needs to be passed via state or config
        # Use a new session here
        from app.database import AsyncSessionLocal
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
                    owner_id=memory.owner_id, approval_status=memory.approval_status
                )
                memory.mem0_memory_id = mem0_id
                await db.commit()
        saved.append({"memory_id": memory.id, "title": memory.title,
                       "class": memory.memory_class, "status": memory.approval_status})
        await emit(state["conversation_id"], "memory_proposal",
                   {"memory_id": memory.id, "title": memory.title,
                    "class": memory.memory_class, "status": memory.approval_status,
                    "canonical_summary": formatted.canonical_summary})
    return {"current_step": "persist"}
```

### respond_node
```python
async def respond_node(state: AgentState) -> dict:
    messages = state.get("messages", [])
    final = messages[-1].content if messages else "I was unable to generate a response."
    await emit(state["conversation_id"], "agent_complete",
               {"response": final,
                "retrieved": state.get("retrieved_memories", []),
                "proposals": state.get("pending_proposals", [])})
    return {"final_response": final, "current_step": "complete"}
```

### error_node
```python
async def error_node(state: AgentState) -> dict:
    msg = state.get("error", "Max steps exceeded. Partial response returned.")
    await emit(state["conversation_id"], "agent_step", {"step": "error", "message": msg})
    return {"final_response": f"I encountered an error: {msg}", "current_step": "error"}
```

Also define system prompts as constants in nodes.py:
```python
EXECUTIVE_SYSTEM_PROMPT = """You are the Executive AI Assistant for {name}.
You are the boss's second brain. After responding, evaluate everything for memory-worthiness.
Call propose_memory for: decisions made, preferences stated, strategies discussed,
tasks created, client facts, org policies. Be explicit when proposing.
Your memories will govern how other users are assisted across the org.
Call request_human_approval if a memory would be high-stakes org-level and you are uncertain."""

ASSISTANT_SYSTEM_PROMPT = """You are a helpful assistant with access to approved Executive memories.
ALWAYS search for relevant memories before answering.
When a memory shapes your answer, cite it: '📌 [memory title]'.
Answer the way the Executive would, based on their documented decisions.
Never invent preferences not in memory. If no memory is relevant, say so and answer generally."""
```

---

## Task 4 — chat/router.py

File: /backend/app/chat/router.py

```python
from fastapi import APIRouter, Depends
from app.auth.dependencies import get_current_user, require_role
from app.schemas import ChatRequest, ChatResponse
from app.agent.graph import get_graph
from app.agent.tools import create_tools
from app.models import User, AgentRun
from app.database import AsyncSessionLocal
from uuid import uuid4
from langchain_core.messages import HumanMessage
import asyncio

router = APIRouter(prefix="/chat", tags=["chat"])

class ChatRequest(BaseModel):
    message: str
    conversation_id: str
    project_id: Optional[str] = None

class ChatResponse(BaseModel):
    run_id: str
    status: str
    response: Optional[str] = None

@router.post("/executive", response_model=ChatResponse)
async def executive_chat(
    data: ChatRequest,
    current_user: User = Depends(require_role("executive"))
):
    return await _run_agent(data, current_user, mode="executive")

@router.post("/assistant", response_model=ChatResponse)
async def assistant_chat(
    data: ChatRequest,
    current_user: User = Depends(require_role("chief_of_staff", "assistant", "guest"))
):
    return await _run_agent(data, current_user, mode="assistant")

@router.post("/agent/resume/{run_id}", response_model=ChatResponse)
async def resume_agent(run_id: str, current_user: User = Depends(get_current_user)):
    # Load checkpointed state and resume graph
    graph = await get_graph()
    config = {"configurable": {"thread_id": run_id}}
    # Send a null resume signal to continue from interrupt
    result = await graph.ainvoke(None, config=config)
    return ChatResponse(run_id=run_id, status="completed",
                         response=result.get("final_response"))

async def _run_agent(data: ChatRequest, user: User, mode: str) -> ChatResponse:
    run_id = str(uuid4())
    async with AsyncSessionLocal() as db:
        tools = create_tools(user.id, user.role, data.project_id, db, run_id)
        initial_state = {
            "messages": [HumanMessage(content=data.message)],
            "user_id": user.id,
            "role": user.role,
            "project_id": data.project_id,
            "conversation_id": data.conversation_id,
            "agent_run_id": run_id,
            "mode": mode,
            "scratchpad": "",
            "retrieved_memories": [],
            "pending_proposals": [],
            "current_step": "start",
            "step_count": 0,
            "needs_human": False,
            "interrupt_reason": None,
            "final_response": None,
            "error": None,
            "_tools": tools,
        }
        graph = await get_graph()
        config = {"configurable": {"thread_id": data.conversation_id}}
        result = await graph.ainvoke(initial_state, config=config)
        return ChatResponse(
            run_id=run_id,
            status=result.get("current_step", "completed"),
            response=result.get("final_response")
        )
```

Wire into main.py:
```python
from app.chat.router import router as chat_router
app.include_router(chat_router)
```

---

## Verification tests

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@exec.ai","password":"exec123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 1. Executive chat — basic message
curl -X POST http://localhost:8000/chat/executive \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"I prefer to always use dark mode in all tools","conversation_id":"test-conv-001"}'
# Expected: {run_id, status, response} — response is non-empty

# 2. Check that a memory was proposed (check SQLite)
sqlite3 executive_assistant.db "SELECT title, approval_status, confidence_score FROM memories ORDER BY created_at DESC LIMIT 3;"
# Expected: new memory rows from this conversation

# 3. Assistant chat
CAROL_TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"carol@exec.ai","password":"asst123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -X POST http://localhost:8000/chat/assistant \
  -H "Authorization: Bearer $CAROL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"What is the bosss preference on meeting vs async?","conversation_id":"carol-conv-001"}'
# Expected: response mentioning '📌' citation if relevant memory found

# 4. Guest cannot use executive chat
EVE_TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"eve@exec.ai","password":"guest123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -X POST http://localhost:8000/chat/executive \
  -H "Authorization: Bearer $EVE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"Hello","conversation_id":"eve-test"}'
# Expected: 403 Forbidden
```

## Mark done in STATUS.md
Status: DONE
Summary: Full LangGraph agent with 9 nodes, all tools, executive + assistant modes, chat routes
