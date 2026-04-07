# Executive AI Assistant — Claude Code Master Instructions

## What you are building
A production-architecture Executive AI Assistant with governed memory, full agentic
loop, RBAC, and real-time streaming. The boss (Executive) chats and thinks out loud.
The system extracts decisions into governed memory objects. When other users (Assistant,
Guest) chat, the agent retrieves Executive memories and anchors every response to the
boss's documented intelligence.

## How to execute this project
This project is split into 8 phases. Each phase has its own file in /docs/phases/.
You execute ONE phase per Claude Code session to avoid token limits.

### Current phase
Check which phase to run by reading /docs/phases/STATUS.md.
If STATUS.md does not exist, start with PHASE_01.md.

### After completing each phase
1. Run the tests defined at the bottom of that phase file.
2. Write a one-line summary of what was built into /docs/phases/STATUS.md.
3. Mark the phase as DONE in STATUS.md.
4. Stop. Do not start the next phase automatically.

### Batch execution rules (CRITICAL)
- Complete ALL tasks in the current phase before stopping.
- Never skip a task to move faster.
- If a file already exists from a previous phase, EXTEND it — never overwrite it.
- If you hit an error, fix it before moving on. Do not leave broken code.
- After each file is created, confirm it exists with a quick bash check.

---

## Tech Stack (do not deviate)

### AI / Agent
- LLM brain:         Azure OpenAI — gpt-5-mini (default), gpt-5-mini (planning + scoring)
- Agent framework:   LangGraph (state machine, checkpointing, human-in-loop)
- LangChain bridge:  langchain-openai (AzureChatOpenAI)
- Observability:     LangSmith (LANGCHAIN_TRACING_V2=true)

### Memory
- Memory manager:    Mem0 (mem0ai) — extraction, dedup, conflict resolution
- Vector store:      ChromaDB (persistent, ./chroma_data)
- Embeddings:        Azure OpenAI text-embedding-3-small

### Backend
- API framework:     FastAPI + Uvicorn
- ORM:               SQLAlchemy (async) + Alembic migrations
- Database:          SQLite (aiosqlite driver)
- Validation:        Pydantic v2 + pydantic-settings
- Auth:              python-jose[cryptography] + passlib[bcrypt]
- Real-time:         python-socketio (Socket.IO over ASGI)
- Task queue:        Celery + Redis (celery[redis])
- Task monitor:      Flower (port 5555)
- Logging:           structlog

### Frontend
- Framework:         React 18 + Vite
- Routing:           React Router v6
- Styling:           TailwindCSS
- State:             Zustand (auth + memory proposals)
- Server state:      @tanstack/react-query
- HTTP:              axios
- Real-time:         socket.io-client
- Toasts:            react-hot-toast

### Infrastructure
- Containers:        Docker Compose
- Services:          backend, celery_worker, celery_beat, flower, frontend, redis

---

## Azure OpenAI configuration (use everywhere)

```python
from langchain_openai import AzureChatOpenAI
from openai import AzureOpenAI

# Chat model — default (fast operations)
llm_mini = AzureChatOpenAI(
    azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
    azure_deployment=settings.AZURE_OPENAI_MINI_DEPLOYMENT,  # gpt-5-mini
    api_version=settings.AZURE_OPENAI_API_VERSION,
    api_key=settings.AZURE_OPENAI_API_KEY,
    temperature=0.3,
)

# Chat model — reasoning (planning, scoring, formatting)
llm_full = AzureChatOpenAI(
    azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
    azure_deployment=settings.AZURE_OPENAI_FULL_DEPLOYMENT,  # gpt-5-mini
    api_version=settings.AZURE_OPENAI_API_VERSION,
    api_key=settings.AZURE_OPENAI_API_KEY,
    temperature=0.1,
)

# Embeddings client (for Mem0 / ChromaDB)
embeddings_client = AzureOpenAI(
    azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
    api_key=settings.AZURE_OPENAI_API_KEY,
    api_version=settings.AZURE_OPENAI_API_VERSION,
)
```

---

## Folder structure (build exactly this)

```
/backend
  /app
    main.py
    config.py
    database.py
    models.py
    schemas.py
    /auth
      router.py
      service.py
      dependencies.py
    /memory
      router.py
      service.py
      policy_engine.py
      formatter.py
      vector_store.py
    /agent
      graph.py
      nodes.py
      tools.py
      checkpointer.py
      confidence.py
      proactive.py
    /projects
      router.py
      service.py
    /chat
      router.py
      service.py
    /tasks
      celery_app.py
      memory_tasks.py
      proactive_tasks.py
    /realtime
      socket_manager.py
  /migrations
/frontend
  /src
    /pages
      LoginPage.jsx
      ExecutiveChatPage.jsx
      AssistantChatPage.jsx
      ProjectChatPage.jsx
      MemoryManagerPage.jsx
      ProjectsPage.jsx
      AuditLogPage.jsx
    /components
      /chat
        ChatWindow.jsx
        MessageBubble.jsx
        AgentStepStream.jsx
        MemoryToast.jsx
        MemoryCitation.jsx
      /memory
        MemoryCard.jsx
        MemoryManagerPanel.jsx
        RBACscopeModal.jsx
        AuditTrailDrawer.jsx
        EditMemoryModal.jsx
      /layout
        Sidebar.jsx
        Header.jsx
    /hooks
      useAgent.js
      useMemories.js
    /store
      authStore.js
      memoryStore.js
    /context
      SocketContext.jsx
/docs
  /phases
    PHASE_01.md  through  PHASE_08.md
    STATUS.md
CLAUDE.md          ← this file
docker-compose.yml
.env.example
README.md
```

---

## .env variables (always required)

```
# Azure OpenAI
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=
AZURE_OPENAI_API_VERSION=2024-02-01
AZURE_OPENAI_MINI_DEPLOYMENT=gpt-5-mini
AZURE_OPENAI_FULL_DEPLOYMENT=gpt-5-mini
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small

# LangSmith
LANGCHAIN_API_KEY=
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=executive-assistant

# Auth
JWT_SECRET_KEY=change-this-in-production
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480

# Redis + Celery
REDIS_URL=redis://redis:6379/0

# ChromaDB
CHROMA_PATH=./chroma_data
```

---

## RBAC permission matrix (enforce in every route)

| Permission              | Executive | Chief of Staff | Assistant | Guest |
|-------------------------|-----------|----------------|-----------|-------|
| Create memory           | YES       | NO             | NO        | NO    |
| Read all memories       | YES       | approved only  | scoped    | scoped|
| Approve / reject        | YES       | YES            | NO        | NO    |
| Edit canonical_summary  | YES       | YES            | NO        | NO    |
| Edit raw_content        | YES       | NO             | NO        | NO    |
| Delete (soft)           | YES       | NO             | NO        | NO    |
| View audit log          | YES       | YES            | NO        | NO    |
| Manage projects         | YES       | members only   | NO        | NO    |
| Chat (executive mode)   | YES       | NO             | NO        | NO    |
| Chat (assistant mode)   | NO        | YES            | YES       | YES   |

Non-executive memory queries MUST always filter:
  is_deleted = false
  AND approval_status IN ('approved', 'auto_saved')
  AND user_role IN visibility_scope (JSON array column)

---

## Memory classes and their storage formats

| Class             | Storage format | Auto-save? | Vector-indexed? |
|-------------------|---------------|------------|-----------------|
| session           | summary        | YES        | after approval  |
| personal          | summary        | if <200chr | YES             |
| project           | json           | NO         | after approval  |
| task              | json           | YES        | YES             |
| org               | key_value      | NO         | after approval  |
| external_research | key_value      | NO         | after approval  |

---

## Memory confidence threshold
Only propose a memory if confidence_score >= 0.65.
Store confidence_score on every memory regardless.
Confidence is scored by a separate LLM call (gpt-5-mini) before persisting.

---

## Agent graph node order
START → load_state → plan → recall → execute (loop) → score → interrupt? → persist → respond → END
Error path: execute → error_node → END (if step_count > 15)

## Real-time events (Socket.IO, emit on every state change)
- agent_step       {step, message, data}
- tool_call        {tool_name, args, result_summary}
- memory_proposal  {memory_id, title, class, status, canonical_summary}
- interrupt        {run_id, reason, data}
- proactive_memory {title, class, summary}
- agent_complete   {response, proposals, retrieved}

---

## Seed users (always create on first startup)
| Email           | Password | Role            | Projects     |
|-----------------|----------|-----------------|--------------|
| alice@exec.ai   | exec123  | executive       | all          |
| bob@exec.ai     | cos123   | chief_of_staff  | all          |
| carol@exec.ai   | asst123  | assistant       | Alpha, Beta  |
| dave@exec.ai    | asst456  | assistant       | Alpha        |
| eve@exec.ai     | guest123 | guest           | Beta         |

---

## Code quality rules
- All backend functions must be async.
- All database calls use async SQLAlchemy sessions.
- All routes must have Pydantic request/response models.
- Every route must check RBAC via the require_role() dependency.
- Never hardcode secrets — always read from settings.
- Every memory write must produce an audit_log entry.
- All LLM calls must be wrapped in try/except with graceful fallback.
