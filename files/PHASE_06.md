# Phase 06 — Celery Background Tasks, Socket.IO Real-Time, Proactive Memory

## Read first
Read CLAUDE.md and STATUS.md. Phases 01–05 must be DONE.

## What this phase builds
- Celery app + Redis broker setup
- Background tasks: session summarizer, memory consolidation, memory expiry
- Proactive memory task (async relevance check per message)
- Socket.IO server wired into FastAPI
- Flower monitoring at port 5555
- Full docker-compose.yml with all services

---

## Task 1 — realtime/socket_manager.py

File: /backend/app/realtime/socket_manager.py

```python
import socketio

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=["http://localhost:5173"],
    logger=False,
    engineio_logger=False
)

@sio.event
async def connect(sid, environ, auth):
    print(f"Socket connected: {sid}")

@sio.event
async def disconnect(sid):
    print(f"Socket disconnected: {sid}")

@sio.event
async def join_conversation(sid, data):
    """Client joins a conversation room to receive agent events."""
    conversation_id = data.get("conversation_id")
    if conversation_id:
        await sio.enter_room(sid, conversation_id)
        await sio.emit("joined", {"conversation_id": conversation_id}, to=sid)
```

Edit /backend/app/main.py — mount Socket.IO:
```python
import socketio
from app.realtime.socket_manager import sio

socket_app = socketio.ASGIApp(sio, app)
# Replace `app` with `socket_app` in uvicorn call:
# uvicorn app.main:socket_app --reload
```

Also update Dockerfile CMD:
```dockerfile
CMD ["uvicorn", "app.main:socket_app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Task 2 — tasks/celery_app.py

File: /backend/app/tasks/celery_app.py

```python
from celery import Celery
from celery.schedules import crontab
from app.config import settings

celery_app = Celery(
    "executive_assistant",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.tasks.memory_tasks",
        "app.tasks.proactive_tasks",
    ]
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "nightly-consolidation": {
            "task": "app.tasks.memory_tasks.consolidate_memories",
            "schedule": crontab(hour=2, minute=0),
            "kwargs": {"owner_id": "all"}
        },
        "nightly-expire": {
            "task": "app.tasks.memory_tasks.expire_old_memories",
            "schedule": crontab(hour=3, minute=0),
        }
    }
)
```

---

## Task 3 — tasks/memory_tasks.py

File: /backend/app/tasks/memory_tasks.py

```python
import asyncio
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
        from app.realtime.socket_manager import sio
        from uuid import uuid4
        from datetime import datetime

        llm = AzureChatOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            azure_deployment=settings.azure_openai_mini_deployment,
            api_version=settings.azure_openai_api_version,
            api_key=settings.azure_openai_api_key,
            temperature=0.2,
        )
        transcript = "\n".join([f"{m['role']}: {m['content']}" for m in messages])
        response = await llm.ainvoke([
            SystemMessage(content="Summarize this conversation into a 3-5 sentence session memory. Focus on decisions, tasks, and key facts discussed."),
            HumanMessage(content=transcript)
        ])
        summary = response.content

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
                visibility_scope=[],
                source_conversation_id=conversation_id,
                created_by=user_id,
                approval_status="pending_approval",
                confidence_score=0.75,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(memory)
            await db.commit()

        await sio.emit("memory_proposal", {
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
                result = await db.execute(select(User.id).where(User.role == "executive"))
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
        from datetime import datetime
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Memory).where(
                    Memory.expires_at != None,
                    Memory.expires_at < datetime.utcnow(),
                    Memory.is_deleted == False
                )
            )
            memories = result.scalars().all()
            for m in memories:
                m.is_deleted = True
                m.deleted_at = datetime.utcnow()
                m.deleted_by = "system"
                if m.mem0_memory_id:
                    from app.memory.vector_store import vector_store
                    await vector_store.remove_memory(m.mem0_memory_id)
            await db.commit()
    asyncio.run(_run())
```

---

## Task 4 — tasks/proactive_tasks.py

File: /backend/app/tasks/proactive_tasks.py

```python
import asyncio
import redis as redis_client
from app.tasks.celery_app import celery_app
from app.config import settings

@celery_app.task
def check_proactive_relevance(conversation_id: str, message: str, user_id: str, role: str, project_id: str = None):
    """
    Called async (fire-and-forget) on every user message.
    Searches for high-relevance memories not yet shown in this session.
    If found (score > 0.85), pushes a proactive_memory Socket.IO event.
    Uses Redis to deduplicate — same memory won't be pushed twice per session.
    """
    async def _run():
        from app.memory.vector_store import vector_store
        from app.realtime.socket_manager import sio

        results = await vector_store.search_memories(
            query=message, role=role, owner_id=user_id,
            project_id=project_id, top_k=3
        )

        r = redis_client.from_url(settings.redis_url)
        dedup_key = f"proactive:{conversation_id}"

        for result in results:
            score = result.get("score", 0.0)
            memory_id = result.get("metadata", {}).get("memory_id", "")
            if score >= 0.85 and memory_id:
                already_shown = r.sismember(dedup_key, memory_id)
                if not already_shown:
                    r.sadd(dedup_key, memory_id)
                    r.expire(dedup_key, 3600)  # 1 hour session window
                    await sio.emit("proactive_memory", {
                        "title": result.get("metadata", {}).get("title", ""),
                        "class": result.get("metadata", {}).get("memory_class", ""),
                        "summary": result.get("memory", ""),
                        "score": round(score, 3)
                    }, room=conversation_id)

    asyncio.run(_run())
```

Add a route to trigger session summarization:
Edit /backend/app/chat/router.py — add:
```python
@router.post("/session/end")
async def end_session(
    data: dict,
    current_user: User = Depends(get_current_user)
):
    from app.tasks.memory_tasks import summarize_session
    summarize_session.delay(
        conversation_id=data["conversation_id"],
        user_id=current_user.id,
        messages=data.get("messages", [])
    )
    return {"status": "session_summary_queued"}
```

Also trigger proactive check in chat routes — add this line
at the start of `_run_agent()` (non-blocking):
```python
from app.tasks.proactive_tasks import check_proactive_relevance
check_proactive_relevance.delay(
    conversation_id=data.conversation_id,
    message=data.message,
    user_id=user.id,
    role=user.role,
    project_id=data.project_id
)
```

---

## Task 5 — Complete docker-compose.yml

File: /docker-compose.yml (replace skeleton from Phase 01)

```yaml
version: "3.9"

services:
  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]
    volumes: ["redis_data:/data"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports: ["8000:8000"]
    env_file: .env
    volumes:
      - ./chroma_data:/app/chroma_data
      - ./executive_assistant.db:/app/executive_assistant.db
      - ./agent_checkpoints.db:/app/agent_checkpoints.db
    depends_on:
      redis:
        condition: service_healthy
    command: uvicorn app.main:socket_app --host 0.0.0.0 --port 8000 --reload

  celery_worker:
    build:
      context: ./backend
      dockerfile: Dockerfile
    command: celery -A app.tasks.celery_app worker --loglevel=info --concurrency=4
    env_file: .env
    volumes:
      - ./chroma_data:/app/chroma_data
      - ./executive_assistant.db:/app/executive_assistant.db
    depends_on:
      redis:
        condition: service_healthy

  celery_beat:
    build:
      context: ./backend
      dockerfile: Dockerfile
    command: celery -A app.tasks.celery_app beat --loglevel=info
    env_file: .env
    depends_on:
      redis:
        condition: service_healthy

  flower:
    build:
      context: ./backend
      dockerfile: Dockerfile
    command: celery -A app.tasks.celery_app flower --port=5555
    ports: ["5555:5555"]
    env_file: .env
    depends_on: [redis]

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports: ["5173:5173"]
    depends_on: [backend]

volumes:
  redis_data:
```

Create /frontend/Dockerfile:
```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev"]
```

---

## Verification tests

```bash
# Start Redis
docker run -d -p 6379:6379 redis:7-alpine

# Start Celery worker (in a separate terminal)
cd backend
celery -A app.tasks.celery_app worker --loglevel=info

# Start Flower (in a separate terminal)
celery -A app.tasks.celery_app flower --port=5555

# Check Flower is running
curl http://localhost:5555/api/workers
# Expected: JSON with worker info

# Start server
uvicorn app.main:socket_app --reload

# Test Socket.IO connection (use browser console or wscat)
# wscat -c ws://localhost:8000/socket.io/?EIO=4&transport=websocket
# Send: 40  (connect packet)
# Expected: 40 (connected response)

# Test proactive task fires
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"carol@exec.ai","password":"asst123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -X POST http://localhost:8000/chat/assistant \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"Tell me about the Q3 goals","conversation_id":"carol-proactive-test"}'
# Check Celery worker logs — should see check_proactive_relevance task

# Test end session
curl -X POST http://localhost:8000/chat/session/end \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"conversation_id":"carol-proactive-test","messages":[{"role":"user","content":"Tell me about Q3"},{"role":"assistant","content":"Q3 goal is $2M ARR"}]}'
# Check Celery worker logs — summarize_session task should run
# Check SQLite: new session memory should appear with pending_approval status
sqlite3 executive_assistant.db "SELECT title, approval_status FROM memories WHERE memory_class='session' ORDER BY created_at DESC LIMIT 1;"
```

## Mark done in STATUS.md
Status: DONE
Summary: Celery + Redis + Flower wired, Socket.IO mounted, proactive memory + session summarizer working
