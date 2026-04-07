# Phase 04 — Mem0 + ChromaDB Vector Store + Project Routes

## Read first
Read CLAUDE.md and STATUS.md. Phases 01–03 must be DONE.

## What this phase builds
- Real VectorStoreService using Mem0 + ChromaDB + Azure OpenAI embeddings
- Replace all vector store stubs from Phase 03 with real calls
- Re-index seed memories on startup
- Project CRUD routes with RBAC

---

## Task 1 — memory/vector_store.py

File: /backend/app/memory/vector_store.py

```python
import json
import chromadb
from mem0 import Memory
from app.config import settings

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
            "azure_endpoint": settings.azure_openai_endpoint,
            "api_key": settings.azure_openai_api_key,
            "api_version": settings.azure_openai_api_version,
        }
    },
    "llm": {
        "provider": "azure_openai",
        "config": {
            "model": settings.azure_openai_mini_deployment,
            "azure_endpoint": settings.azure_openai_endpoint,
            "api_key": settings.azure_openai_api_key,
            "api_version": settings.azure_openai_api_version,
        }
    }
}

class VectorStoreService:
    def __init__(self):
        self.mem0 = Memory.from_config(MEM0_CONFIG)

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
        result = self.mem0.add(
            messages=[{"role": "user", "content": text}],
            user_id=owner_id,
            metadata=metadata
        )
        # Mem0 returns list of results
        if result and isinstance(result, list):
            return result[0].get("id", memory_id)
        return memory_id

    async def search_memories(
        self,
        query: str,
        role: str,
        owner_id: str,
        project_id: str | None = None,
        top_k: int = 6
    ) -> list[dict]:
        """Semantic search with RBAC post-filtering."""
        # Fetch more than needed to allow for filtering
        results = self.mem0.search(query, user_id=owner_id, limit=top_k * 3)
        filtered = []
        for r in results:
            meta = r.get("metadata", {})
            scope = json.loads(meta.get("visibility_scope", "[]"))
            if role == "executive":
                filtered.append(r)
            elif role in scope:
                r_project = meta.get("project_id", "")
                if project_id is None or r_project == project_id or r_project == "":
                    filtered.append(r)
            if len(filtered) >= top_k:
                break
        return filtered[:top_k]

    async def update_memory(self, mem0_memory_id: str, new_text: str):
        """Update an existing memory's vector."""
        try:
            self.mem0.update(mem0_memory_id, data=new_text)
        except Exception:
            pass  # Non-critical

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
```

---

## Task 2 — Replace stubs in memory/router.py

Edit /backend/app/memory/router.py:

Remove the stub functions `_stub_index` and `_stub_remove`.
Import `vector_store` from `app.memory.vector_store`.

In POST /memories route, after `create_memory()`:
```python
if memory.approval_status in ("auto_saved", "approved"):
    mem0_id = await vector_store.index_memory(
        memory_id=memory.id,
        title=memory.title,
        canonical_summary=memory.canonical_summary,
        memory_class=memory.memory_class,
        visibility_scope=memory.visibility_scope,
        project_id=memory.project_id,
        owner_id=memory.owner_id,
        approval_status=memory.approval_status
    )
    memory.mem0_memory_id = mem0_id
    await db.commit()
    await db.refresh(memory)
    await memory_service.write_audit(db, memory.id, "vector_indexed", current_user.id)
```

In PATCH /memories/{id}/approve route:
```python
mem0_id = await vector_store.index_memory(...)
# update memory.mem0_memory_id in DB
await memory_service.write_audit(db, memory.id, "vector_indexed", current_user.id)
```

In PATCH /memories/{id}/reject route:
```python
if memory.mem0_memory_id:
    await vector_store.remove_memory(memory.mem0_memory_id)
    await memory_service.write_audit(db, memory.id, "vector_removed", current_user.id)
```

In PATCH /memories/{id} (edit) route:
```python
if memory.mem0_memory_id and memory.approval_status in ("approved", "auto_saved"):
    await vector_store.update_memory(
        memory.mem0_memory_id,
        f"{memory.title}. {memory.canonical_summary}"
    )
```

In DELETE /memories/{id} route:
```python
if memory.mem0_memory_id:
    await vector_store.remove_memory(memory.mem0_memory_id)
    await memory_service.write_audit(db, memory.id, "vector_removed", current_user.id)
```

---

## Task 3 — Re-index seed memories on startup

Edit /backend/app/seed.py — at the end of seed_database(), after creating memories:

```python
# Index approved/auto_saved seed memories into ChromaDB
from app.memory.vector_store import vector_store
for memory in created_memories:
    if memory.approval_status in ("approved", "auto_saved"):
        mem0_id = await vector_store.index_memory(
            memory_id=memory.id,
            title=memory.title,
            canonical_summary=memory.canonical_summary,
            memory_class=memory.memory_class,
            visibility_scope=memory.visibility_scope,
            project_id=memory.project_id,
            owner_id=memory.owner_id,
            approval_status=memory.approval_status
        )
        memory.mem0_memory_id = mem0_id
await db.commit()
print("Seed memories indexed to ChromaDB")
```

Note: seed.py must receive a `db` session — pass it from `lifespan()` in main.py.

---

## Task 4 — projects/service.py

File: /backend/app/projects/service.py

```python
async def create_project(db, name, description, created_by) -> Project
async def get_projects(db, role, user_id) -> list[Project]
  # executive: all projects
  # others: only projects where user_id in member_ids
async def add_member(db, project_id, user_id, added_by) -> Project
async def remove_member(db, project_id, user_id, removed_by) -> Project
```

---

## Task 5 — projects/router.py + schemas

Add to schemas.py:
```python
class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None

class ProjectOut(BaseModel):
    id: str
    name: str
    description: Optional[str]
    created_by: str
    member_ids: List[str]
    created_at: datetime
    model_config = {"from_attributes": True}

class AddMemberRequest(BaseModel):
    user_id: str
```

File: /backend/app/projects/router.py
```python
router = APIRouter(prefix="/projects", tags=["projects"])

POST   /projects
  → require_role("executive")

GET    /projects
  → all roles (filtered in service)

POST   /projects/{id}/members
  → require_role("executive", "chief_of_staff")
  → body: AddMemberRequest
  → also updates user.project_ids in users table

DELETE /projects/{id}/members/{user_id}
  → require_role("executive", "chief_of_staff")
```

Wire into main.py:
```python
from app.projects.router import router as projects_router
app.include_router(projects_router)
```

---

## Verification tests

```bash
# Get token
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@exec.ai","password":"exec123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 1. Create a memory and verify it's indexed to ChromaDB
MEMORY=$(curl -s -X POST http://localhost:8000/memories \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"memory_class":"personal","title":"Loves dark mode","raw_content":"Always dark mode. No exceptions."}')
echo $MEMORY | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('mem0_memory_id'))"
# Expected: non-null mem0_memory_id

# 2. Verify ChromaDB data folder exists
ls ./chroma_data
# Expected: chroma.sqlite3 or similar files

# 3. Get projects list
curl http://localhost:8000/projects -H "Authorization: Bearer $TOKEN"
# Expected: 2 projects (Alpha, Beta)

# 4. Create a project
curl -X POST http://localhost:8000/projects \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Project Gamma","description":"New initiative"}'
# Expected: new project object

# 5. Carol can only see her projects
CAROL_TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"carol@exec.ai","password":"asst123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
curl http://localhost:8000/projects -H "Authorization: Bearer $CAROL_TOKEN"
# Expected: only Alpha and Beta (not Gamma unless added)
```

## Mark done in STATUS.md
Status: DONE
Summary: Mem0 + ChromaDB wired, vector stubs replaced with real calls, projects CRUD done
