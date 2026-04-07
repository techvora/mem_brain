# Phase 01 — Infrastructure, Configuration, Database, Seed Data

## Read first
Read CLAUDE.md in the repo root before starting. It has the full tech stack,
folder structure, .env variables, and code quality rules.

## What this phase builds
- Project scaffolding (folders, pyproject.toml / requirements.txt)
- Pydantic settings (config.py)
- Async SQLAlchemy engine (database.py)
- All SQLAlchemy ORM models (models.py)
- Alembic migrations
- Startup seed data (5 users, 2 projects, 6 memories)
- docker-compose.yml skeleton (services defined, not all wired yet)
- .env.example

## Do NOT build in this phase
- Any routes or API logic
- Any agent logic
- Any frontend code

---

## Task 1 — Scaffold the project

Create the full folder structure exactly as defined in CLAUDE.md.
Create empty __init__.py files in every Python package folder.
Create /backend/requirements.txt with ALL of these packages (exact names):

```
fastapi==0.115.0
uvicorn[standard]==0.30.6
python-dotenv==1.0.1
sqlalchemy[asyncio]==2.0.36
aiosqlite==0.20.0
alembic==1.13.3
pydantic[email]==2.9.2
pydantic-settings==2.5.2
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-socketio==5.11.4
celery[redis]==5.4.0
redis==5.1.1
flower==2.0.1
structlog==24.4.0
langchain-openai==0.2.3
langgraph==0.2.28
langsmith==0.1.131
mem0ai==0.1.29
chromadb==0.5.15
openai==1.51.0
httpx==0.27.2
python-multipart==0.0.12
```

Create /frontend/package.json with:
```json
{
  "name": "executive-assistant-ui",
  "version": "1.0.0",
  "scripts": {
    "dev": "vite --host",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.27.0",
    "axios": "^1.7.7",
    "zustand": "^5.0.0",
    "@tanstack/react-query": "^5.59.0",
    "react-hot-toast": "^2.4.1",
    "socket.io-client": "^4.8.0"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.3.2",
    "vite": "^5.4.8",
    "tailwindcss": "^3.4.13",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.47"
  }
}
```

---

## Task 2 — config.py

File: /backend/app/config.py

Create a Pydantic Settings class that reads from .env:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Azure OpenAI
    azure_openai_endpoint: str
    azure_openai_api_key: str
    azure_openai_api_version: str = "2024-02-01"
    azure_openai_mini_deployment: str = "gpt-5-mini"
    azure_openai_full_deployment: str = "gpt-5-mini"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"

    # LangSmith
    langchain_api_key: str = ""
    langchain_tracing_v2: str = "true"
    langchain_project: str = "executive-assistant"

    # Auth
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # ChromaDB
    chroma_path: str = "./chroma_data"

    # DB
    database_url: str = "sqlite+aiosqlite:///./executive_assistant.db"

settings = Settings()
```

---

## Task 3 — database.py

File: /backend/app/database.py

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.config import settings

engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

---

## Task 4 — models.py (ALL models in one file)

File: /backend/app/models.py

Create these SQLAlchemy models exactly:

### User model
```python
class User(Base):
    __tablename__ = "users"
    id = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    name = mapped_column(String, nullable=False)
    email = mapped_column(String, unique=True, nullable=False)
    hashed_password = mapped_column(String, nullable=False)
    role = mapped_column(String, nullable=False)  # executive|chief_of_staff|assistant|guest
    project_ids = mapped_column(JSON, default=list)
    created_at = mapped_column(DateTime, default=datetime.utcnow)
```

### Project model
```python
class Project(Base):
    __tablename__ = "projects"
    id = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    name = mapped_column(String, nullable=False)
    description = mapped_column(Text, nullable=True)
    created_by = mapped_column(String, nullable=False)
    member_ids = mapped_column(JSON, default=list)
    created_at = mapped_column(DateTime, default=datetime.utcnow)
```

### Memory model
```python
class Memory(Base):
    __tablename__ = "memories"
    id = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    memory_class = mapped_column(String, nullable=False)
    title = mapped_column(String, nullable=False)
    raw_content = mapped_column(Text, nullable=False)
    canonical_summary = mapped_column(Text, nullable=False)
    storage_format = mapped_column(String, nullable=False)  # summary|json|key_value
    formatted_content = mapped_column(Text, nullable=False)
    linked_entities = mapped_column(JSON, default=list)
    project_id = mapped_column(String, nullable=True)
    owner_id = mapped_column(String, nullable=False)
    visibility_scope = mapped_column(JSON, default=list)  # list of roles
    source_conversation_id = mapped_column(String, nullable=True)
    created_by = mapped_column(String, nullable=False)
    approval_status = mapped_column(String, nullable=False)  # auto_saved|pending_approval|approved|rejected
    approved_by = mapped_column(String, nullable=True)
    approved_at = mapped_column(DateTime, nullable=True)
    confidence_score = mapped_column(Float, default=0.0)
    retention_days = mapped_column(Integer, nullable=True)
    expires_at = mapped_column(DateTime, nullable=True)
    edit_history = mapped_column(JSON, default=list)
    is_deleted = mapped_column(Boolean, default=False)
    deleted_at = mapped_column(DateTime, nullable=True)
    deleted_by = mapped_column(String, nullable=True)
    chroma_doc_id = mapped_column(String, nullable=True)
    mem0_memory_id = mapped_column(String, nullable=True)
    audit_references = mapped_column(JSON, default=list)
    created_at = mapped_column(DateTime, default=datetime.utcnow)
    updated_at = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

### AgentRun model
```python
class AgentRun(Base):
    __tablename__ = "agent_runs"
    id = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id = mapped_column(String, nullable=False)
    conversation_id = mapped_column(String, nullable=False)
    status = mapped_column(String, default="running")  # running|awaiting_human|completed|failed|cancelled
    agent_mode = mapped_column(String, nullable=False)  # executive|assistant
    current_step = mapped_column(String, nullable=True)
    step_count = mapped_column(Integer, default=0)
    max_steps = mapped_column(Integer, default=15)
    scratchpad = mapped_column(Text, nullable=True)
    tool_call_history = mapped_column(JSON, default=list)
    input_message = mapped_column(Text, nullable=False)
    final_response = mapped_column(Text, nullable=True)
    memory_proposals = mapped_column(JSON, default=list)
    retrieved_memories = mapped_column(JSON, default=list)
    interrupt_reason = mapped_column(String, nullable=True)
    interrupt_data = mapped_column(JSON, nullable=True)
    langsmith_run_id = mapped_column(String, nullable=True)
    created_at = mapped_column(DateTime, default=datetime.utcnow)
    updated_at = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

### AuditLog model
```python
class AuditLog(Base):
    __tablename__ = "audit_log"
    id = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    memory_id = mapped_column(String, nullable=False)
    event_type = mapped_column(String, nullable=False)
    # valid event_types: created|updated|approved|rejected|deleted|restored|
    #                    scope_changed|vector_indexed|vector_removed|
    #                    confidence_scored|agent_retrieved|agent_proposed
    performed_by = mapped_column(String, nullable=False)
    timestamp = mapped_column(DateTime, default=datetime.utcnow)
    metadata_ = mapped_column("metadata", JSON, default=dict)
```

---

## Task 5 — Alembic setup

Run in /backend:
  alembic init migrations

Edit alembic.ini:
  sqlalchemy.url = (leave blank — we override in env.py)

Edit migrations/env.py:
  Import Base from app.models
  Import settings from app.config
  Set target_metadata = Base.metadata
  Set config.set_main_option("sqlalchemy.url", settings.database_url)
  Use run_migrations_online() with async engine

Generate first migration:
  alembic revision --autogenerate -m "initial_schema"

Apply migration:
  alembic upgrade head

Verify: all 5 tables exist in executive_assistant.db

---

## Task 6 — Seed data

File: /backend/app/seed.py

Create an async function seed_database() that:
1. Checks if any user exists — if yes, returns immediately (idempotent)
2. Creates 5 users (hashed passwords via passlib bcrypt)
3. Creates 2 projects
4. Creates 6 seed memories (see table below)
5. Prints "Seed complete" to stdout

Seed users:
  alice@exec.ai  / exec123   → executive
  bob@exec.ai    / cos123    → chief_of_staff
  carol@exec.ai  / asst123   → assistant, project_ids: [alpha_id, beta_id]
  dave@exec.ai   / asst456   → assistant, project_ids: [alpha_id]
  eve@exec.ai    / guest123  → guest, project_ids: [beta_id]

Seed projects:
  "Project Alpha" → created_by: alice_id, member_ids: [carol_id, dave_id]
  "Client Beta"   → created_by: alice_id, member_ids: [carol_id, eve_id]

Seed memories (all owner_id = alice_id):
  1. class=personal, auto_saved, confidence=0.82
     title="Alice prefers async communication over meetings"
     raw_content="I hate sync meetings. Always async first."
     canonical_summary="The Executive strongly prefers asynchronous communication..."
     storage_format=summary, visibility_scope=["chief_of_staff","assistant"]

  2. class=project, approved, confidence=0.91, project_id=alpha_id
     title="Project Alpha Q3 goal: $2M ARR"
     visibility_scope=["assistant"]

  3. class=task, auto_saved, confidence=0.88
     title="Follow up Client Beta contract by Oct 15"
     formatted_content as JSON: {title, assigned_to: "carol", due_date, status: "open"}
     visibility_scope=["chief_of_staff"]

  4. class=org, pending_approval, confidence=0.95
     title="No vendor contract above $50k without board approval"
     visibility_scope=[]

  5. class=external_research, pending_approval, confidence=0.71
     title="Competitor X launched new pricing model"
     visibility_scope=[]

  6. class=session, auto_saved, confidence=0.60
     title="Alice discussed Q4 budget planning with Bob"
     visibility_scope=[]

---

## Task 7 — main.py skeleton

File: /backend/app/main.py

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import init_db
from app.seed import seed_database

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await seed_database()
    yield

app = FastAPI(title="Executive AI Assistant", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health():
    return {"status": "ok", "phase": 1}
```

---

## Task 8 — .env.example

File: /.env.example (repo root)

```
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-key-here
AZURE_OPENAI_API_VERSION=2024-02-01
AZURE_OPENAI_MINI_DEPLOYMENT=gpt-5-mini
AZURE_OPENAI_FULL_DEPLOYMENT=gpt-5-mini
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-small
LANGCHAIN_API_KEY=
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=executive-assistant
JWT_SECRET_KEY=replace-with-32-char-random-string
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480
REDIS_URL=redis://redis:6379/0
CHROMA_PATH=./chroma_data
DATABASE_URL=sqlite+aiosqlite:///./executive_assistant.db
```

---

## Task 9 — docker-compose.yml skeleton

File: /docker-compose.yml (repo root)

```yaml
version: "3.9"
services:
  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]
    volumes: ["redis_data:/data"]

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports: ["8000:8000"]
    env_file: .env
    volumes:
      - ./chroma_data:/app/chroma_data
      - ./executive_assistant.db:/app/executive_assistant.db
    depends_on: [redis]
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports: ["5173:5173"]
    depends_on: [backend]

volumes:
  redis_data:
```

Also create /backend/Dockerfile:
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Verification tests — run these before marking phase DONE

```bash
# 1. Install deps and start server
cd backend
pip install -r requirements.txt
cp ../.env.example .env   # fill in real values or use placeholders

# 2. Run migrations
alembic upgrade head

# 3. Start server
uvicorn app.main:app --reload

# 4. Check health endpoint
curl http://localhost:8000/health
# Expected: {"status":"ok","phase":1}

# 5. Confirm DB has all 5 tables
sqlite3 executive_assistant.db ".tables"
# Expected: users projects memories agent_runs audit_log

# 6. Confirm seed ran
sqlite3 executive_assistant.db "SELECT email, role FROM users;"
# Expected: 5 rows

# 7. Confirm memories seeded
sqlite3 executive_assistant.db "SELECT title, approval_status FROM memories;"
# Expected: 6 rows
```

## Mark done in STATUS.md
After all 7 checks pass, update STATUS.md Phase 01 row:
  Status: DONE
  Summary: Infra scaffolded, DB schema created, 5 tables, seed data loaded
