import asyncio
from datetime import datetime
from app.tasks.celery_app import celery_app


@celery_app.task(bind=True, max_retries=3)
def summarize_session(self, conversation_id: str, user_id: str, messages: list):
    """
    Called after 'End Session' button clicked.
    1. Calls gpt-5-mini to summarize the conversation.
    2. Creates a session-class memory with pending_approval status.
    3. Emits Socket.IO event to notify Executive.
    """
    async def _run():
        from langchain_openai import AzureChatOpenAI
        from langchain_core.messages import SystemMessage, HumanMessage
        from app.config import settings
        from app.models import Memory
        from app.database import AsyncSessionLocal

        from uuid import uuid4

        llm = AzureChatOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            azure_deployment=settings.azure_openai_mini_deployment,
            api_version=settings.azure_openai_api_version,
            api_key=settings.azure_openai_api_key,
            temperature=1.0,
        )
        transcript = "\n".join([f"{m['role']}: {m['content']}" for m in messages])
        try:
            response = await llm.ainvoke([
                SystemMessage(content=(
                    "Summarize this conversation into a 3-5 sentence session memory. "
                    "Focus on decisions, tasks, and key facts discussed."
                )),
                HumanMessage(content=transcript),
            ])
            summary = response.content
        except Exception:
            summary = transcript[:500]

        now = datetime.utcnow()
        async with AsyncSessionLocal() as db:
            memory = Memory(
                id=str(uuid4()),
                memory_class="session",
                title=f"Session summary — {conversation_id[:8]}",
                raw_content=transcript[:2000],
                canonical_summary=summary,
                storage_format="summary",
                formatted_content=summary,
                linked_entities=[],
                owner_id=user_id,
                visibility_scope=["assistant"],
                source_conversation_id=conversation_id,
                created_by=user_id,
                approval_status="pending_approval",
                confidence_score=0.75,
                edit_history=[],
                created_at=now,
                updated_at=now,
            )
            db.add(memory)
            await db.commit()
            await db.refresh(memory)

        from app.realtime.sse_manager import sse_manager
        await sse_manager.emit(conversation_id, "memory_proposal", {
            "memory_id": memory.id,
            "title": memory.title,
            "class": "session",
            "status": "pending_approval",
            "canonical_summary": summary,
            "requires_approval": True,
        })

    asyncio.run(_run())


@celery_app.task
def consolidate_memories(owner_id: str):
    """Nightly Mem0 deduplication and conflict resolution."""
    async def _run():
        from app.memory.vector_store import vector_store
        if owner_id == "all":
            from app.database import AsyncSessionLocal
            from app.models import User
            from sqlalchemy import select
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(User.id).where(User.role == "executive")
                )
                ids = [row[0] for row in result.all()]
            for uid in ids:
                await vector_store.consolidate(uid)
        else:
            await vector_store.consolidate(owner_id)

    asyncio.run(_run())


@celery_app.task
def expire_old_memories():
    """Soft-delete memories past their expiry date."""
    async def _run():
        from app.database import AsyncSessionLocal
        from app.models import Memory
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Memory).where(
                    Memory.expires_at.isnot(None),
                    Memory.expires_at < datetime.utcnow(),
                    Memory.is_deleted == False,  # noqa: E712
                )
            )
            memories = result.scalars().all()
            for m in memories:
                m.is_deleted = True
                m.deleted_at = datetime.utcnow()
                m.deleted_by = "system"
            await db.commit()

        # Remove from vector store after DB commit
        from app.memory.vector_store import vector_store
        for m in memories:
            if m.mem0_memory_id:
                await vector_store.remove_memory(m.mem0_memory_id)

    asyncio.run(_run())
