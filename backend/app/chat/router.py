from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.auth.dependencies import get_current_user, require_role
from app.models import User
from app.database import get_db, AsyncSessionLocal
from app.agent.graph import get_graph
from app.agent.tools import create_tools
from langchain_core.messages import HumanMessage
from uuid import uuid4

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    conversation_id: str
    project_id: Optional[str] = None
    memory_class: Optional[str] = None


class ChatResponse(BaseModel):
    run_id: str
    status: str
    response: Optional[str] = None


from fastapi.responses import StreamingResponse
import asyncio
import json

@router.post("/chat/executive")
async def executive_chat(
    data: ChatRequest,
    current_user: User = Depends(require_role("executive")),
):
    return _stream_agent(data, current_user, "executive")


@router.post("/chat/assistant")
async def assistant_chat(
    data: ChatRequest,
    current_user: User = Depends(require_role("chief_of_staff", "assistant", "guest")),
):
    return _stream_agent(data, current_user, "assistant")


def _stream_agent(data: ChatRequest, user: User, mode: str):
    from app.realtime.sse_manager import sse_manager
    async def event_generator():
        queue = sse_manager.start_stream(data.conversation_id)
        task = asyncio.create_task(_run_agent(data, user, mode))
        try:
            while True:
                msg = await queue.get()
                if msg is None:
                    break
                yield f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
        finally:
            sse_manager.remove_stream(data.conversation_id)
            if not task.done():
                task.cancel()
    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/agent/resume/{run_id}", response_model=ChatResponse)
async def resume_agent(
    run_id: str,
    current_user: User = Depends(get_current_user),
):
    """Resume a human-interrupted agent run."""
    async with get_graph() as graph:
        config = {"configurable": {"thread_id": run_id}}
        result = await graph.ainvoke(None, config=config)
    return ChatResponse(
        run_id=run_id,
        status="completed",
        response=result.get("final_response"),
    )


@router.post("/session/end")
async def end_session(
    data: dict,
    current_user: User = Depends(get_current_user),
):
    from app.tasks.memory_tasks import summarize_session
    summarize_session.delay(
        conversation_id=data["conversation_id"],
        user_id=current_user.id,
        messages=data.get("messages", []),
    )
    return {"status": "session_summary_queued"}

@router.get("/chat/sessions")
async def get_chat_sessions(current_user: User = Depends(get_current_user)):
    from app.models import AgentRun
    from sqlalchemy import select, desc
    async with AsyncSessionLocal() as db:
        # Sidebar should be USER-CENTRIC (only show my sessions)
        result = await db.execute(
            select(AgentRun)
            .where(AgentRun.user_id == current_user.id)
            .order_by(desc(AgentRun.created_at))
        )
        runs = result.scalars().all()
        
        sessions = {}
        for r in runs:
            if r.conversation_id not in sessions:
                sessions[r.conversation_id] = {
                    "id": r.conversation_id,
                    "title": r.input_message[:40] + "..." if len(r.input_message) > 40 else r.input_message,
                    "updated_at": r.created_at.isoformat()
                }
            else:
                sessions[r.conversation_id]["title"] = r.input_message[:40] + "..." if len(r.input_message) > 40 else r.input_message
                
        return sorted(list(sessions.values()), key=lambda x: x["updated_at"], reverse=True)


@router.get("/chat/sessions/{conversation_id}")
async def get_session_history(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.models import AgentRun
    from sqlalchemy import select, asc
    
    # Administrative roles can see the full thread; others only see their own turns
    stmt = select(AgentRun).where(AgentRun.conversation_id == conversation_id)
    if current_user.role not in ["executive", "chief_of_staff", "assistant"]:
        stmt = stmt.where(AgentRun.user_id == current_user.id)
        
    result = await db.execute(stmt.order_by(asc(AgentRun.created_at)))
    runs = result.scalars().all()
    
    messages = []
    for r in runs:
        # User message
        messages.append({"role": "user", "content": r.input_message})
        # Assistant final answer
        if r.final_response:
            messages.append({"role": "assistant", "content": r.final_response})
            
    return {"messages": messages}

async def _run_agent(data: ChatRequest, user: User, mode: str):
    from app.models import AgentRun
    run_id = str(uuid4())
    try:
        # Fire-and-forget proactive relevance check
        try:
            from app.tasks.proactive_tasks import check_proactive_relevance
            check_proactive_relevance.delay(
                conversation_id=data.conversation_id,
                message=data.message,
                user_id=user.id,
                role=user.role,
                project_id=data.project_id,
            )
        except Exception:
            pass

        async with AsyncSessionLocal() as db:
            tools = create_tools(user.id, user.role, data.project_id, db, run_id)
            initial_state = {
                "messages": [HumanMessage(content=data.message)],
                "user_id": user.id,
                "role": user.role,
                "project_id": data.project_id,
                "memory_class": data.memory_class,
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
            }
            
            # Create the initial run record
            agent_run = AgentRun(
                id=run_id,
                user_id=user.id,
                conversation_id=data.conversation_id,
                agent_mode=mode,
                input_message=data.message,
                status="running",
            )
            db.add(agent_run)
            await db.commit()

            async with get_graph() as graph:
                config = {"configurable": {"thread_id": data.conversation_id, "tools": tools}}
                result = await graph.ainvoke(initial_state, config=config)
                
            # Update and finalize the run record
            agent_run.status = result.get("current_step", "completed")
            agent_run.final_response = result.get("final_response")
            agent_run.step_count = result.get("step_count", 0)
            agent_run.scratchpad = result.get("scratchpad")
            agent_run.retrieved_memories = [r.get("memory") for r in result.get("retrieved_memories", [])]
            
            await db.merge(agent_run)
            await db.commit()
    finally:
        from app.realtime.sse_manager import sse_manager
        sse_manager.end_stream(data.conversation_id)
