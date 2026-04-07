# Phase 03 — Memory Service, Policy Engine, Formatter, Confidence Scorer, Memory Routes

## Read first
Read CLAUDE.md and STATUS.md. Phases 01 and 02 must be DONE.

## What this phase builds
- PolicyEngine: classifies memory risk → auto_save vs require_approval
- MemoryFormatter: LLM call (gpt-5-mini) → canonical_summary + storage_format + formatted_content
- ConfidenceScorer: LLM call (gpt-5-mini) → score 0.0–1.0 per memory proposal
- MemoryService: CRUD + audit log writes
- All /memories REST routes
- Pydantic schemas for memory objects

---

## Task 1 — Add memory schemas to schemas.py

Append to /backend/app/schemas.py:

```python
class MemoryClass(str, Enum):
    session = "session"
    personal = "personal"
    project = "project"
    task = "task"
    org = "org"
    external_research = "external_research"

class ApprovalStatus(str, Enum):
    auto_saved = "auto_saved"
    pending_approval = "pending_approval"
    approved = "approved"
    rejected = "rejected"

class StorageFormat(str, Enum):
    summary = "summary"
    json = "json"
    key_value = "key_value"

class MemoryCreate(BaseModel):
    memory_class: MemoryClass
    title: str
    raw_content: str
    linked_entities: List[str] = []
    project_id: Optional[str] = None
    source_conversation_id: Optional[str] = None

class MemoryUpdate(BaseModel):
    title: Optional[str] = None
    canonical_summary: Optional[str] = None

class ApproveMemoryRequest(BaseModel):
    visibility_scope: List[str]  # list of roles: executive|chief_of_staff|assistant|guest

class MemoryOut(BaseModel):
    id: str
    memory_class: str
    title: str
    canonical_summary: str
    storage_format: str
    formatted_content: str
    linked_entities: List[str]
    project_id: Optional[str]
    owner_id: str
    visibility_scope: List[str]
    approval_status: str
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    confidence_score: float
    edit_history: List[dict]
    is_deleted: bool
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}

class MemoryOutExecutive(MemoryOut):
    # Executive also sees raw_content and formatted_content
    raw_content: str

class AuditLogOut(BaseModel):
    id: str
    memory_id: str
    event_type: str
    performed_by: str
    timestamp: datetime
    metadata_: dict
    model_config = {"from_attributes": True}
```

---

## Task 2 — memory/policy_engine.py

File: /backend/app/memory/policy_engine.py

```python
from dataclasses import dataclass

@dataclass
class PolicyDecision:
    action: str  # "auto_save" | "require_approval"
    reason: str

class PolicyEngine:
    def classify(
        self,
        memory_class: str,
        content: str,
        linked_entities: list
    ) -> PolicyDecision:
        # Sensitive entity check — always require approval
        for entity in linked_entities:
            if str(entity).startswith("sensitive:"):
                return PolicyDecision("require_approval", "Sensitive entity detected")

        if memory_class == "session":
            return PolicyDecision("auto_save", "Bounded session context")

        if memory_class == "personal":
            if len(content) < 200:
                return PolicyDecision("auto_save", "Low-risk personal fact")
            return PolicyDecision("require_approval", "Detailed personal memory")

        if memory_class == "task":
            return PolicyDecision("auto_save", "Operational task, low-risk")

        if memory_class in ("project", "org", "external_research"):
            return PolicyDecision("require_approval", f"{memory_class} memories require explicit approval")

        return PolicyDecision("require_approval", "Default safe fallback")

policy_engine = PolicyEngine()
```

---

## Task 3 — memory/formatter.py

File: /backend/app/memory/formatter.py

Uses gpt-5-mini (llm_full) to format every memory before saving.

```python
import json
from dataclasses import dataclass
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.config import settings

@dataclass
class FormattedMemory:
    canonical_summary: str
    storage_format: str  # summary | json | key_value
    formatted_content: str

SYSTEM_PROMPT = """You are a memory formatter for an Executive AI system.
Given raw conversation content and its memory class, produce ONLY this JSON
(no markdown, no explanation):
{
  "canonical_summary": "2-4 sentence plain English summary always suitable for display",
  "storage_format": "summary" | "json" | "key_value",
  "formatted_content": "<content in the chosen format>"
}

Format guide:
  personal, session → storage_format: "summary" (narrative prose)
  project → storage_format: "json"
    keys: objective, decisions, stakeholders, next_steps, risks
  task → storage_format: "json"
    keys: task_title, assigned_to, due_date, status, dependencies, notes
  org → storage_format: "key_value"
    format: rule_name: rule_text (one per line)
  external_research → storage_format: "key_value"
    format: source: finding (one per line)"""

class MemoryFormatter:
    def __init__(self):
        self.llm = AzureChatOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            azure_deployment=settings.azure_openai_full_deployment,
            api_version=settings.azure_openai_api_version,
            api_key=settings.azure_openai_api_key,
            temperature=0.1,
        )

    async def format(self, memory_class: str, raw_content: str) -> FormattedMemory:
        try:
            response = await self.llm.ainvoke([
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=f"memory_class: {memory_class}\n\nraw_content:\n{raw_content}")
            ])
            data = json.loads(response.content)
            return FormattedMemory(
                canonical_summary=data["canonical_summary"],
                storage_format=data["storage_format"],
                formatted_content=data["formatted_content"]
                    if isinstance(data["formatted_content"], str)
                    else json.dumps(data["formatted_content"])
            )
        except Exception as e:
            # Graceful fallback
            return FormattedMemory(
                canonical_summary=raw_content[:300],
                storage_format="summary",
                formatted_content=raw_content
            )

memory_formatter = MemoryFormatter()
```

---

## Task 4 — memory/confidence.py (reuse in agent too)

File: /backend/app/agent/confidence.py

```python
import json
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.config import settings

SCORE_PROMPT = """Given this conversation turn and proposed memory, score 0.0–1.0.
Respond ONLY with JSON: {"score": float, "reason": "one sentence"}

Scoring:
  +0.4 if this is a genuine decision, preference, or fact (not small talk)
  +0.3 if it is specific and actionable
  +0.2 if it is novel (not obvious common knowledge)
  +0.1 if the source context is clear
  -0.3 if it sounds like filler, greeting, or irrelevant chat"""

class ConfidenceScorer:
    def __init__(self):
        self.llm = AzureChatOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            azure_deployment=settings.azure_openai_full_deployment,
            api_version=settings.azure_openai_api_version,
            api_key=settings.azure_openai_api_key,
            temperature=0.0,
        )

    async def score(self, conversation_turn: str, proposed_title: str, proposed_content: str) -> tuple[float, str]:
        try:
            prompt = f"conversation_turn:\n{conversation_turn}\n\nproposed_memory_title: {proposed_title}\nproposed_content:\n{proposed_content}"
            response = await self.llm.ainvoke([
                SystemMessage(content=SCORE_PROMPT),
                HumanMessage(content=prompt)
            ])
            data = json.loads(response.content)
            score = max(0.0, min(1.0, float(data["score"])))
            return score, data.get("reason", "")
        except Exception:
            return 0.5, "Scoring failed — using default"

confidence_scorer = ConfidenceScorer()
```

---

## Task 5 — memory/service.py

File: /backend/app/memory/service.py

All database operations for memories + audit log.
Key methods (all async):

```python
async def create_memory(db, data: MemoryCreate, created_by: str) -> Memory:
    # 1. Run formatter (LLM call)
    # 2. Run policy engine
    # 3. Save to SQLite with approval_status from policy
    # 4. Write audit_log entry (event_type="created")
    # Returns the Memory ORM object

async def get_memories(db, role: str, user_id: str, project_id: str = None) -> list[Memory]:
    # Filter by:
    #   is_deleted = false
    #   if role != "executive": approval_status IN ('approved','auto_saved')
    #   if role != "executive": role must be in visibility_scope JSON array
    #   if project_id: also filter by project_id

async def get_pending(db) -> list[Memory]:
    # approval_status = 'pending_approval' AND is_deleted = false

async def approve_memory(db, memory_id: str, visibility_scope: list, approved_by: str) -> Memory:
    # Set approval_status='approved', approved_by, approved_at, visibility_scope
    # Write audit_log (event_type="approved", metadata={"visibility_scope": scope})
    # Return updated memory (vector indexing happens in the route after this call)

async def reject_memory(db, memory_id: str, rejected_by: str) -> Memory:
    # Set approval_status='rejected'
    # Write audit_log (event_type="rejected")

async def edit_memory(db, memory_id: str, update: MemoryUpdate, edited_by: str) -> Memory:
    # Append to edit_history before saving: {ts, by, field, before, after}
    # Write audit_log (event_type="updated")

async def soft_delete_memory(db, memory_id: str, deleted_by: str) -> Memory:
    # Set is_deleted=True, deleted_at, deleted_by
    # Write audit_log (event_type="deleted")

async def get_audit_log(db, memory_id: str) -> list[AuditLog]:
    # Return all audit entries for this memory ordered by timestamp

async def write_audit(db, memory_id: str, event_type: str, performed_by: str, metadata: dict = {}):
    # Internal helper — creates AuditLog row + commits
```

---

## Task 6 — memory/router.py

File: /backend/app/memory/router.py

```python
router = APIRouter(prefix="/memories", tags=["memories"])

POST   /memories
  → require_role("executive")
  → calls memory_service.create_memory()
  → if auto_saved: calls vector_store.index_memory() [stub for now, wire in Phase 04]
  → returns MemoryOut

GET    /memories
  → all roles (filtered by RBAC in service layer)
  → query params: ?memory_class=&approval_status=&project_id=
  → executive gets MemoryOutExecutive (includes raw_content)
  → others get MemoryOut (canonical_summary only)

GET    /memories/pending
  → require_role("executive", "chief_of_staff")
  → returns list[MemoryOut]

PATCH  /memories/{id}/approve
  → require_role("executive", "chief_of_staff")
  → body: ApproveMemoryRequest
  → calls service.approve_memory()
  → calls vector_store.index_memory() [stub for now]
  → returns MemoryOut

PATCH  /memories/{id}/reject
  → require_role("executive", "chief_of_staff")
  → calls service.reject_memory()
  → calls vector_store.remove_memory() [stub for now]
  → returns MemoryOut

PATCH  /memories/{id}
  → require_role("executive")
  → body: MemoryUpdate
  → calls service.edit_memory()
  → if memory was approved: calls vector_store.update_memory() [stub]
  → returns MemoryOut

DELETE /memories/{id}
  → require_role("executive")
  → calls service.soft_delete_memory()
  → calls vector_store.remove_memory() [stub]
  → returns {"deleted": true}

GET    /memories/{id}/audit
  → require_role("executive", "chief_of_staff")
  → returns list[AuditLogOut]
```

Note: vector_store calls are stubs that just log for now.
They will be properly implemented in Phase 04.
Use this stub in memory/router.py for now:
```python
async def _stub_index(memory): pass
async def _stub_remove(memory): pass
```

---

## Task 7 — Wire memory router into main.py

```python
from app.memory.router import router as memory_router
app.include_router(memory_router)
```

---

## Verification tests

```bash
# Login as alice (executive)
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@exec.ai","password":"exec123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 1. List all memories (executive sees everything)
curl http://localhost:8000/memories -H "Authorization: Bearer $TOKEN"
# Expected: 6 seed memories

# 2. List pending memories
curl http://localhost:8000/memories/pending -H "Authorization: Bearer $TOKEN"
# Expected: 2 pending memories (org + external_research)

# 3. Create a new memory
curl -X POST http://localhost:8000/memories \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"memory_class":"personal","title":"Test memory","raw_content":"I prefer dark mode always."}'
# Expected: new memory with canonical_summary + storage_format + approval_status

# 4. Approve a pending memory
PENDING_ID=$(curl -s http://localhost:8000/memories/pending \
  -H "Authorization: Bearer $TOKEN" | python3 -c "import sys,json; print(json.load(sys.stdin)[0]['id'])")

curl -X PATCH http://localhost:8000/memories/$PENDING_ID/approve \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"visibility_scope":["assistant","chief_of_staff"]}'
# Expected: approval_status=approved, visibility_scope set

# 5. View audit log for that memory
curl http://localhost:8000/memories/$PENDING_ID/audit \
  -H "Authorization: Bearer $TOKEN"
# Expected: at least 2 events (created + approved)

# 6. Login as Carol (assistant) and try to list memories
CAROL_TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"carol@exec.ai","password":"asst123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl http://localhost:8000/memories -H "Authorization: Bearer $CAROL_TOKEN"
# Expected: only memories where 'assistant' is in visibility_scope

# 7. Carol tries to approve a memory (should fail)
curl -X PATCH http://localhost:8000/memories/$PENDING_ID/approve \
  -H "Authorization: Bearer $CAROL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"visibility_scope":["assistant"]}'
# Expected: 403 Forbidden
```

## Mark done in STATUS.md
Status: DONE
Summary: Policy engine, formatter, confidence scorer, full memory CRUD with RBAC and audit log
