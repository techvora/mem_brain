from langchain_core.tools import tool
from typing import Optional


def create_tools(user_id: str, role: str, project_id: Optional[str], db_session, run_id: str):
    """Factory — creates tool set bound to the current user's context."""

    @tool
    async def propose_memory(
        memory_class: str,
        title: str,
        raw_content: str,
        linked_entities: list = [],
        project_id_override: str = None,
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
            owner_id=user_id,
            project_id=project_id,
            top_k=top_k,
        )
        return [
            {
                "title": r.get("metadata", {}).get("title", r.get("memory", "")),
                "class": r.get("metadata", {}).get("memory_class", "unknown"),
                "summary": r.get("memory", ""),
                "score": round(r.get("score", 0.0), 3),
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
            Memory.is_deleted == False,  # noqa: E712
            Memory.approval_status.in_(["auto_saved", "approved"]),
        )
        if filter_project_id:
            q = q.where(Memory.project_id == filter_project_id)
        result = await db_session.execute(q)
        tasks = result.scalars().all()
        return [{"id": t.id, "title": t.title, "summary": t.canonical_summary} for t in tasks]

    @tool
    async def mark_task_complete(memory_id: str) -> dict:
        """Mark a task memory as complete by soft-deleting it."""
        import app.memory.service as memory_service
        from app.memory.vector_store import vector_store
        memory = await memory_service.soft_delete_memory(db_session, memory_id, user_id)
        if memory and memory.mem0_memory_id:
            await vector_store.remove_memory(memory.mem0_memory_id)
        return {"success": True, "memory_id": memory_id}

    @tool
    async def request_human_approval(reason: str, context_data: dict = {}) -> dict:
        """Pause the agent and request human input before proceeding."""
        return {"needs_human": True, "reason": reason, "data": context_data}

    @tool
    async def search_project_context(query: str, search_project_id: str) -> list:
        """Search memories scoped to a specific project."""
        from app.memory.vector_store import vector_store
        return await vector_store.search_memories(
            query=query, role=role, owner_id=user_id,
            project_id=search_project_id, top_k=4,
        )

    return [
        propose_memory,
        recall_memories,
        check_open_tasks,
        mark_task_complete,
        request_human_approval,
        search_project_context,
    ]
