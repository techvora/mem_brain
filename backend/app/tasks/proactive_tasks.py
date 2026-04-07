import asyncio
from app.tasks.celery_app import celery_app
from app.config import settings


@celery_app.task
def check_proactive_relevance(
    conversation_id: str,
    message: str,
    user_id: str,
    role: str,
    project_id: str = None,
):
    """
    Called fire-and-forget on every user message.
    Searches for high-relevance memories not yet shown in this session.
    If found (score > 0.85), pushes a proactive_memory Socket.IO event.
    Uses Redis to deduplicate — same memory won't be pushed twice per session.
    """
    async def _run():
        import redis as redis_client
        from app.memory.vector_store import vector_store
        from app.realtime.sse_manager import sse_manager

        try:
            results = await vector_store.search_memories(
                query=message, role=role, owner_id=user_id,
                project_id=project_id, top_k=3,
            )

            r = redis_client.from_url(settings.redis_url)
            dedup_key = f"proactive:{conversation_id}"

            for result in results:
                score = result.get("score", 0.0)
                meta = result.get("metadata", {})
                memory_id = meta.get("memory_id", "")
                if score >= 0.85 and memory_id:
                    already_shown = r.sismember(dedup_key, memory_id)
                    if not already_shown:
                        r.sadd(dedup_key, memory_id)
                        r.expire(dedup_key, 3600)  # 1-hour session window
                        await sse_manager.emit(conversation_id, "proactive_memory", {
                            "title": meta.get("title", ""),
                            "class": meta.get("memory_class", ""),
                            "summary": result.get("memory", ""),
                            "score": round(score, 3),
                        })
        except Exception as e:
            print(f"Proactive relevance check failed: {e}")

    asyncio.run(_run())
