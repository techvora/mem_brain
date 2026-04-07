# Executive AI Assistant

> A production-grade AI assistant with governed memory, RBAC, LangGraph agentic loop, and real-time streaming.

## Architecture

| Component | Role |
|---|---|
| **FastAPI** (port 8000) | Backend API, auth, memory CRUD, project management |
| **LangGraph** | 9-node state machine: plan → recall → execute → score → persist → respond |
| **Mem0 + ChromaDB** | Vector memory store with semantic search |
| **Azure OpenAI** | GPT mini (chat + planning) · text-embedding-3-small (embeddings) |
| **Celery + Redis** | Background tasks: session summarizer, nightly consolidation, memory expiry |
| **Flower** (port 5555) | Celery task monitor |
| **React 18** (port 5173) | Frontend: RBAC-aware, real-time agent streaming |
| **Socket.IO** | Real-time agent step events, memory proposal toasts, proactive suggestions |

## Prerequisites

- Python 3.11+
- Node 18+
- Docker + Docker Compose
- Azure OpenAI resource with:
  - `gpt-4o-mini` deployment (chat + planning)
  - `text-embedding-3-small` deployment (embeddings)
- Redis (via Docker or local)
- LangSmith account (optional, for tracing)

## Quick Start — Docker

```bash
git clone <repo>
cd Mem_brain
cp .env.example .env
# Fill in .env values (Azure keys, JWT secret, etc.)
docker-compose up --build
```

| URL | Service |
|---|---|
| http://localhost:5173 | Frontend |
| http://localhost:8000/docs | Backend Swagger UI |
| http://localhost:5555 | Flower (Celery monitor) |

## Quick Start — Local Dev

```bash
# Terminal 1: Redis
docker run -d -p 6379:6379 redis:7-alpine

# Terminal 2: Backend
cd backend
pip install -r requirements.txt
cp ../.env.example .env   # fill values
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

## Test Credentials

| Email | Password | Role | Access |
|---|---|---|---|
| alice@exec.ai | exec123 | Executive | Full system |
| bob@exec.ai | cos123 | Chief of Staff | Approve/reject memories |
| carol@exec.ai | asst123 | Assistant | Chat + scoped memory view |
| dan@exec.ai | asst123 | Assistant | Chat + scoped memory view |
| eve@exec.ai | guest123 | Guest | Chat + limited view |

## Demo Walkthrough

1. Login as **alice@exec.ai**
2. In Executive Chat, type: *"We never do calls with clients on Fridays. Always move to Monday."*
3. Watch the agent step stream: planning → recall → execute → scoring → persisting
4. Memory toast appears (pending approval or auto-saved)
5. Go to **Memory Manager** → approve the memory → select *Assistant + Chief of Staff* scope
6. Log out → login as **carol@exec.ai**
7. In My Chat, type: *"Can I schedule a call with the client on Friday afternoon?"*
8. Agent retrieves the memory → response cites 📌 "No Friday client calls"

## Reset Database

```bash
rm -f backend/executive_assistant.db backend/agent_checkpoints.db
rm -rf chroma_data/
# Restart server — seed data re-runs automatically
```

## LangSmith Tracing

Set `LANGCHAIN_TRACING_V2=true` and `LANGCHAIN_API_KEY=<your-key>` in `.env`.
Visit [smith.langchain.com](https://smith.langchain.com) → project `executive-assistant`.

## Environment Variables

See [.env.example](./.env.example) for the full reference with descriptions.

## Production Checklist

Before deploying to production:

- [ ] Replace SQLite with PostgreSQL (`DATABASE_URL`, install `asyncpg`)
- [ ] Replace file-based ChromaDB with Qdrant or Pinecone for scale
- [ ] Add rate limiting (`slowapi`) on all routes
- [ ] Add request logging middleware (`structlog`)
- [ ] Set `JWT_SECRET_KEY` to a 64-char random string
- [ ] Set CORS `allow_origins` to your actual frontend domain
- [ ] Enable HTTPS (reverse proxy with nginx or Caddy)
- [ ] Set Celery worker concurrency based on load
- [ ] Add Sentry or OpenTelemetry for error tracking
- [ ] Restrict Flower to internal network or add auth

## Acceptance Criteria (18 total)

### Agentic Loop
- [ ] 1. Executive message triggers full LangGraph graph: plan→recall→execute→score→persist→respond
- [ ] 2. Agent streams live step trace to frontend via Socket.IO
- [ ] 3. Agent exceeding 15 steps fails gracefully with partial response
- [ ] 4. Interrupted agents resume via POST /agent/resume/{run_id}
- [ ] 5. LangSmith shows full trace of every agent run

### Memory
- [ ] 6. Confidence scorer discards small-talk (score < 0.65)
- [ ] 7. Mem0 deduplication: re-stating same fact updates, not duplicates
- [ ] 8. Approved memory immediately searchable via ChromaDB
- [ ] 9. Rejected memory removed from ChromaDB
- [ ] 10. Nightly consolidation task visible in Flower

### RBAC
- [ ] 11. Assistant gets "📌 Based on Executive memory" citation in responses
- [ ] 12. Assistant NEVER sees raw_content or formatted_content
- [ ] 13. Guest only sees memories with "guest" in visibility_scope
- [ ] 14. Chief of Staff can approve but cannot create memories

### Proactive
- [ ] 15. Proactive memory card appears when relevance score > 0.85
- [ ] 16. Same memory not pushed twice in one session

### Session
- [ ] 17. "End Session" → Celery task runs → pending memory appears for Executive
- [ ] 18. Session memory requires Executive approval before being searchable
