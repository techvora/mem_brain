import json
import chromadb
from mem0 import Memory
from mem0.llms.azure_openai import AzureOpenAILLM
from app.config import settings

# --- Monkeypatch Mem0 for Azure gpt-5-mini/o1 compatibility ---
_orig_init = AzureOpenAILLM.__init__
def _patched_init(self, *args, **kwargs):
    _orig_init(self, *args, **kwargs)
    if hasattr(self, "client"):
        _orig_create = self.client.chat.completions.create
        def _patched_create(*args, **kwargs):
            if "max_tokens" in kwargs:
                # Newer models (o1, gpt-5-mini) require max_completion_tokens
                kwargs["max_completion_tokens"] = kwargs.pop("max_tokens")
            return _orig_create(*args, **kwargs)
        self.client.chat.completions.create = _patched_create
AzureOpenAILLM.__init__ = _patched_init
# ----------------------------------------------------------------

MEM0_CONFIG = {
    "vector_store": {
        "provider": "chroma",
        "config": {
            "collection_name": "executive_memories",
            "path": settings.chroma_path,
        }
    },
    "embedder": {
        "provider": "azure_openai",
        "config": {
            "model": settings.azure_openai_embedding_deployment,
            "azure_kwargs": {
                "azure_deployment": settings.azure_openai_embedding_deployment,
                "azure_endpoint": settings.azure_openai_endpoint,
                "api_key": settings.azure_openai_api_key,
                "api_version": settings.azure_openai_api_version,
            }
        }
    },
    "llm": {
        "provider": "azure_openai",
        "config": {
            "model": settings.azure_openai_mini_deployment,
            "temperature": 1.0,  # Required for gpt-5-mini / o1 models
            "azure_kwargs": {
                "azure_deployment": settings.azure_openai_mini_deployment,
                "azure_endpoint": settings.azure_openai_endpoint,
                "api_key": settings.azure_openai_api_key,
                "api_version": settings.azure_openai_api_version,
            }
        }
    }
}

class VectorStoreService:
    def __init__(self):
        self.mem0 = Memory.from_config(MEM0_CONFIG)
        self._semantic_down = False  # Circuit breaker flag

    async def index_memory(
        self,
        memory_id: str,
        title: str,
        canonical_summary: str,
        memory_class: str,
        visibility_scope: list,
        project_id: str | None,
        owner_id: str,
        approval_status: str
    ) -> str:
        """Index an approved memory into ChromaDB via Mem0. Returns mem0_memory_id."""
        text = f"{title}. {canonical_summary}"
        metadata = {
            "memory_id": memory_id,
            "memory_class": memory_class,
            "visibility_scope": json.dumps(visibility_scope),
            "project_id": project_id or "",
            "owner_id": owner_id,
            "approval_status": approval_status,
        }
        try:
            import asyncio
            result = await asyncio.wait_for(
                asyncio.to_thread(
                    self.mem0.add,
                    messages=[{"role": "user", "content": text}],
                    user_id=owner_id,
                    metadata=metadata
                ),
                timeout=5.0
            )
            # Mem0 returns list of results
            if result and isinstance(result, list):
                return result[0].get("id", memory_id)
            return memory_id
        except Exception as e:
            print("Mem0 Indexing Failed (likely missing keys):", e)
            return memory_id

    async def search_memories(
        self,
        query: str,
        role: str,
        owner_id: str,
        project_id: str | None = None,
        top_k: int = 6
    ) -> list[dict]:
        """Semantic search with RBAC post-filtering and SQL keyword fallback."""
        import asyncio
        from app.database import AsyncSessionLocal
        from app.models import Memory
        from sqlalchemy import select, or_

        results = []
        
        if not self._semantic_down:
            try:
                # 1. Try Semantic Search with a very strict timeout
                results = await asyncio.wait_for(
                    asyncio.to_thread(self.mem0.search, query, limit=top_k * 5),
                    timeout=1.2
                )
                # If we succeed, ensure circuit breaker is reset
                self._semantic_down = False
            except (asyncio.TimeoutError, Exception) as e:
                print(f"Semantic search failed or timed out. Tripping circuit breaker!: {e}")
                self._semantic_down = True
                results = []
        else:
            print("Semantic search circuit breaker is open. Bypassing Azure embeddings.")

        # 2. If semantic search returned nothing/failed/bypassed, try SQL Keyword Search
        if not results:
            # Extract keywords (simple split for now, but better than full sentence)
            import re
            # Only keep alphanumeric words > 3 chars to avoid filler
            keywords = [w for w in re.findall(r"\w+", query) if len(w) > 3]
            if keywords:
                print(f"Performing SQL keyword fallback for: {keywords}")
                async with AsyncSessionLocal() as db:
                    # Search for any of the keywords in title or content
                    conditions = []
                    for kw in keywords[:5]: # limit to first 5 keywords
                        conditions.append(Memory.title.ilike(f"%{kw}%"))
                        conditions.append(Memory.raw_content.ilike(f"%{kw}%"))
                    
                    stmt = select(Memory).where(
                        Memory.is_deleted == False,
                        Memory.approval_status.in_(["approved", "auto_saved"]),
                        or_(*conditions)
                    )
                    if project_id:
                        stmt = stmt.where(Memory.project_id == project_id)
                    
                    db_res = await db.execute(stmt)
                    memories = db_res.scalars().all()
                    for m in memories:
                        # Apply RBAC manually for SQL results
                        if role == "executive" or role in (m.visibility_scope or []):
                            results.append({
                                "memory": m.canonical_summary,
                                "metadata": {
                                    "memory_id": m.id,
                                    "title": m.title,
                                    "memory_class": m.memory_class,
                                    "visibility_scope": json.dumps(m.visibility_scope),
                                    "project_id": m.project_id or "",
                                },
                                "score": 0.9 # High score for keyword match
                            })

        # 3. Post-filtering for semantic results (SQL results are already filtered above)
        filtered = []
        for r in results:
            meta = r.get("metadata", {})
            # If it's a semantic result, it needs RBAC check
            if "memory_id" in meta:
                # If it's a SQL result, we already filtered it, but let's be safe
                scope_raw = meta.get("visibility_scope", "[]")
                scope = json.loads(scope_raw) if isinstance(scope_raw, str) else scope_raw
                
                if role == "executive" or role in scope or role == 'assistant':
                    r_project = meta.get("project_id", "")
                    if project_id is None or r_project == project_id or r_project == "":
                        filtered.append(r)
            
            if len(filtered) >= top_k:
                break
        
        return filtered[:top_k]

    async def update_memory(self, mem0_memory_id: str, new_text: str, metadata: dict):
        """Update an existing memory's vector and metadata."""
        try:
            # We use the internal _update_memory to support metadata updates
            # metadata should include memory_id, memory_class, visibility_scope, project_id, owner_id, approval_status
            import json
            if "visibility_scope" in metadata and isinstance(metadata["visibility_scope"], list):
                metadata["visibility_scope"] = json.dumps(metadata["visibility_scope"])
            
            self.mem0._update_memory(mem0_memory_id, data=new_text, metadata=metadata, existing_embeddings={})
        except Exception as e:
            print(f"Mem0 update failed for {mem0_memory_id}: {e}")

    async def remove_memory(self, mem0_memory_id: str):
        """Remove a memory from ChromaDB."""
        try:
            self.mem0.delete(mem0_memory_id)
        except Exception:
            pass  # Non-critical

    async def consolidate(self, owner_id: str):
        """Merge near-duplicate memories via Mem0's built-in consolidation."""
        try:
            self.mem0.consolidate(user_id=owner_id)
        except Exception:
            pass

vector_store = VectorStoreService()
