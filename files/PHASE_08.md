# Phase 08 — Final Wiring, README, Full Smoke Test, Production Checklist

## Read first
Read CLAUDE.md and STATUS.md. Phases 01–07 must be DONE.

## What this phase builds
- README.md with full setup instructions
- Full end-to-end smoke test
- Fix any wiring gaps between phases
- Confirm all 18 acceptance criteria pass
- Production readiness checklist

---

## Task 1 — Audit all imports and wiring

Check that main.py includes ALL routers:
```python
from app.auth.router import router as auth_router
from app.memory.router import router as memory_router
from app.projects.router import router as projects_router
from app.chat.router import router as chat_router

app.include_router(auth_router)
app.include_router(memory_router)
app.include_router(projects_router)
app.include_router(chat_router)
```

Check that lifespan() calls both init_db() and seed_database():
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_database(db)
    yield
```

Check that uvicorn starts socket_app not app:
```
uvicorn app.main:socket_app --host 0.0.0.0 --port 8000
```

Verify all __init__.py files exist in:
  /backend/app/
  /backend/app/auth/
  /backend/app/memory/
  /backend/app/agent/
  /backend/app/projects/
  /backend/app/chat/
  /backend/app/tasks/
  /backend/app/realtime/

---

## Task 2 — README.md

File: /README.md (repo root)

Write a complete README with these sections:

### Overview
Brief description of the system: Executive AI Assistant with governed memory,
LangGraph agentic loop, RBAC, ChromaDB vector store, Azure OpenAI.

### Architecture
List all key components and their roles:
- FastAPI backend (port 8000)
- LangGraph agent (9-node state machine)
- Mem0 + ChromaDB (vector memory)
- Azure OpenAI gpt-5-mini (chat) + gpt-5-mini (planning/scoring)
- Celery + Redis (background tasks)
- Flower (task monitor, port 5555)
- React 18 frontend (port 5173)
- Socket.IO (real-time agent streaming)

### Prerequisites
- Python 3.11+
- Node 18+
- Docker + Docker Compose
- Azure OpenAI resource with:
    gpt-5-mini deployment
    gpt-5-mini deployment
    text-embedding-3-small deployment
- LangSmith account (free tier)
- Redis (via Docker or local)

### Quick start (Docker)
```bash
git clone <repo>
cd executive-assistant
cp .env.example .env
# Fill in .env values (Azure keys, LangSmith key, JWT secret)
docker-compose up --build
```
Access:
  Frontend: http://localhost:5173
  Backend API: http://localhost:8000/docs
  Flower:   http://localhost:5555

### Quick start (local dev)
```bash
# Terminal 1: Redis
docker run -d -p 6379:6379 redis:7-alpine

# Terminal 2: Backend
cd backend
pip install -r requirements.txt
cp ../.env.example .env  # fill values
alembic upgrade head
uvicorn app.main:socket_app --reload

# Terminal 3: Celery worker
cd backend
celery -A app.tasks.celery_app worker --loglevel=info

# Terminal 4: Frontend
cd frontend
npm install
npm run dev
```

### Test credentials
| Email           | Password | Role            | Access              |
|-----------------|----------|-----------------|---------------------|
| alice@exec.ai   | exec123  | Executive       | Full system         |
| bob@exec.ai     | cos123   | Chief of Staff  | Approve/reject      |
| carol@exec.ai   | asst123  | Assistant       | Chat + view scoped  |
| dave@exec.ai    | asst456  | Assistant       | Chat + view scoped  |
| eve@exec.ai     | guest123 | Guest           | Chat + view limited |

### Demo walkthrough (the key flow)
Step 1: Login as alice@exec.ai
Step 2: In Executive Chat, type: "We never do calls with clients on Fridays. Always move to Monday."
Step 3: Watch agent step stream: planning → recall → execute → scoring → persisting
Step 4: Memory toast appears (pending or auto-saved)
Step 5: Go to Memory Manager → approve the memory, select Assistant + Chief of Staff scope
Step 6: Log out → login as carol@exec.ai
Step 7: In My Chat, type: "Can I schedule a call with the client on Friday afternoon?"
Step 8: Agent retrieves the memory → response cites "📌 No Friday client calls" memory
Step 9: Response says something like: "Based on Executive guidance, Friday calls should be moved to Monday."

### How to reset
```bash
rm -f executive_assistant.db agent_checkpoints.db
rm -rf chroma_data/
# Restart server — seed data will re-run automatically
```

### LangSmith traces
Set LANGCHAIN_TRACING_V2=true in .env
Visit: https://smith.langchain.com → project "executive-assistant"
Every agent run is fully traced with all tool calls and node transitions.

### Environment variables reference
(copy from .env.example with descriptions for each variable)

---

## Task 3 — Full smoke test script

File: /scripts/smoke_test.sh

```bash
#!/bin/bash
set -e
BASE="http://localhost:8000"
echo "=== Executive AI Assistant Smoke Test ==="

# 1. Health check
echo "1. Health check..."
curl -sf $BASE/health | python3 -c "import sys,json; d=json.load(sys.stdin); assert d['status']=='ok'" && echo "PASS"

# 2. Login all 5 users
echo "2. Login all users..."
for email_pass in "alice@exec.ai:exec123" "bob@exec.ai:cos123" "carol@exec.ai:asst123" "dave@exec.ai:asst456" "eve@exec.ai:guest123"; do
  email=$(echo $email_pass | cut -d: -f1)
  pass=$(echo $email_pass | cut -d: -f2)
  curl -sf -X POST $BASE/auth/login -H "Content-Type: application/json" -d "{\"email\":\"$email\",\"password\":\"$pass\"}" | python3 -c "import sys,json; d=json.load(sys.stdin); assert 'access_token' in d" && echo "  PASS: $email"
done

# 3. Get alice's token for subsequent tests
ALICE_TOKEN=$(curl -sf -X POST $BASE/auth/login -H "Content-Type: application/json" -d '{"email":"alice@exec.ai","password":"exec123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 4. List memories (executive sees all)
echo "3. Memory listing (executive)..."
COUNT=$(curl -sf $BASE/memories -H "Authorization: Bearer $ALICE_TOKEN" | python3 -c "import sys,json; print(len(json.load(sys.stdin)))")
[ "$COUNT" -ge 6 ] && echo "PASS: $COUNT memories" || echo "FAIL: expected >=6, got $COUNT"

# 5. Create a new memory
echo "4. Create memory..."
MEMORY=$(curl -sf -X POST $BASE/memories -H "Authorization: Bearer $ALICE_TOKEN" -H "Content-Type: application/json" -d '{"memory_class":"personal","title":"Smoke test memory","raw_content":"This is a smoke test preference."}')
MEMORY_ID=$(echo $MEMORY | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "PASS: created $MEMORY_ID"

# 6. Approve it
echo "5. Approve memory..."
curl -sf -X PATCH $BASE/memories/$MEMORY_ID/approve -H "Authorization: Bearer $ALICE_TOKEN" -H "Content-Type: application/json" -d '{"visibility_scope":["assistant"]}' | python3 -c "import sys,json; d=json.load(sys.stdin); assert d['approval_status']=='approved'" && echo "PASS"

# 7. Get Carol's token
CAROL_TOKEN=$(curl -sf -X POST $BASE/auth/login -H "Content-Type: application/json" -d '{"email":"carol@exec.ai","password":"asst123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 8. Carol chats (assistant mode)
echo "6. Assistant chat..."
RESPONSE=$(curl -sf -X POST $BASE/chat/assistant -H "Authorization: Bearer $CAROL_TOKEN" -H "Content-Type: application/json" -d '{"message":"What are the executives preferences?","conversation_id":"smoke-test-001"}')
echo $RESPONSE | python3 -c "import sys,json; d=json.load(sys.stdin); assert d.get('response')" && echo "PASS"

# 9. Executive chat
echo "7. Executive chat..."
EXEC_RESPONSE=$(curl -sf -X POST $BASE/chat/executive -H "Authorization: Bearer $ALICE_TOKEN" -H "Content-Type: application/json" -d '{"message":"I prefer video calls over audio only.","conversation_id":"smoke-exec-001"}')
echo $EXEC_RESPONSE | python3 -c "import sys,json; d=json.load(sys.stdin); assert d.get('response')" && echo "PASS"

# 10. RBAC: Carol cannot approve memories
echo "8. RBAC enforcement..."
curl -sf -X PATCH $BASE/memories/$MEMORY_ID/approve -H "Authorization: Bearer $CAROL_TOKEN" -H "Content-Type: application/json" -d '{"visibility_scope":["assistant"]}' && echo "FAIL: should have been 403" || echo "PASS: 403 as expected"

# 11. Audit log
echo "9. Audit log..."
AUDIT=$(curl -sf $BASE/memories/$MEMORY_ID/audit -H "Authorization: Bearer $ALICE_TOKEN")
COUNT=$(echo $AUDIT | python3 -c "import sys,json; print(len(json.load(sys.stdin)))")
[ "$COUNT" -ge 2 ] && echo "PASS: $COUNT audit events" || echo "FAIL: expected >=2"

echo ""
echo "=== Smoke test complete ==="
```

---

## Task 4 — Acceptance criteria checklist

Run through each item manually and confirm PASS:

Agentic loop:
  [ ] 1. Executive message triggers LangGraph graph: plan→recall→execute→score→persist→respond
  [ ] 2. Agent streams live step trace to frontend via Socket.IO
  [ ] 3. Agent exceeding 15 steps fails gracefully with partial response
  [ ] 4. Interrupted agents (awaiting_human) resume via /agent/resume
  [ ] 5. LangSmith shows full trace of every agent run

Memory:
  [ ] 6. Confidence scorer discards small-talk (score < 0.65)
  [ ] 7. Mem0 deduplication: re-stating same fact updates, not duplicates
  [ ] 8. Approved memory immediately searchable via ChromaDB
  [ ] 9. Rejected memory removed from ChromaDB
  [ ] 10. Nightly consolidation task visible in Flower

RBAC:
  [ ] 11. Assistant gets "📌 Based on Executive memory" citation in responses
  [ ] 12. Assistant NEVER sees raw_content or formatted_content
  [ ] 13. Guest only sees memories with "guest" in visibility_scope
  [ ] 14. Chief of Staff can approve but cannot create memories

Proactive:
  [ ] 15. Proactive memory card appears when relevance score > 0.85
  [ ] 16. Same memory not pushed twice in one session

Session:
  [ ] 17. "End Session" → Celery task runs → pending memory appears for Executive
  [ ] 18. Session memory requires Executive approval before searchable

---

## Task 5 — Production checklist (note in README)

Before deploying to production:
  [ ] Replace SQLite with PostgreSQL (change DATABASE_URL, install asyncpg)
  [ ] Replace file-based ChromaDB with Qdrant or Pinecone for scale
  [ ] Add rate limiting (slowapi) on all routes
  [ ] Add request logging middleware (structlog)
  [ ] Set JWT_SECRET_KEY to a 64-char random string
  [ ] Set CORS allow_origins to your actual frontend domain
  [ ] Enable HTTPS (reverse proxy with nginx or Caddy)
  [ ] Set Celery worker concurrency based on load
  [ ] Add Sentry or OpenTelemetry for error tracking
  [ ] Restrict Flower to internal network or add auth

---

## Mark done in STATUS.md
Status: DONE
Summary: All 18 acceptance criteria verified, README complete, smoke test script passes

## SYSTEM COMPLETE
When this phase is done, the entire Executive AI Assistant POC is built.
All 8 phases complete. Review STATUS.md for the full summary.
```
