# MemBrain: Backend Architecture & Logic Guide

This document describes the inner workings of the `MemBrain` backend, breaking down the core logical layers to help future developers confidently extend or modify the system.

---

## 1. High-Level Architecture

The backend is built in an event-driven, agentic microservices pattern using:
- **FastAPI**: Core API layer for REST endpoints.
- **SQLAlchemy (Async)**: Relational database (SQLite/PostgreSQL) strictly for truth state, user accounts, logs, and memory metadata.
- **Mem0 + ChromaDB**: Vector database holding text embeddings, used exclusively for semantic similarity search.
- **LangGraph**: State machine orchestrating the AI Agent's "thought process" loop.
- **Celery + Redis**: Background worker queue for handling heavy asynchronous tasks (summarizing chats, data consolidation).
- **Socket.IO**: Real-time websocket connection to stream the agent's internal "thoughts" to the frontend UI.

---

## 2. RBAC (Role-Based Access Control)

RBAC is enforced globally via FastAPI dependencies (`app/auth/dependencies.py`). 

Data is secured around 4 core roles, ascending in privilege:
1. **Guest**: Can only access specific shared projects.
2. **Assistant**: Standard agent-access, can leverage approved active memories to do their job.
3. **Chief of Staff**: Can approve/reject pending memories and set their visibility scopes.
4. **Executive**: Super admin. Owns the memories, can define personal facts, and has full system control.

### How it works:
When an Assistant runs a semantic search, the query includes their role. The Vector Store pulls results from Mem0, but executes a **post-filter** comparing the user's role against the memory's `visibility_scope`. If an `org` memory is scoped only to `["executive", "chief_of_staff"]`, the search drops it before the AI is even allowed to read it.

---

## 3. The LangGraph Agent ("Thinking" Layer)

Located in `app/agent/graph.py` and `app/agent/nodes.py`.
The AI doesn't just call OpenAI linearly. It uses a **State Graph** loop. This makes it deliberate and reliable.

### The Pipeline Nodes:
1. **Load State**: Initializes the graph state with the user's message and user ID.
2. **Plan**: The `llm_full` model creates a private scratchpad plan. *"What do I need to do? What tools should I use?"*
3. **Recall**: Connects to ChromaDB. Fetches the top 4 most semantically relevant memories based on the user's prompt and RBAC scope.
4. **Execute (ReAct Loop)**: This is a `while` loop. The LLM processes the retrieved memories and decides whether to output a final answer OR call a tool (like `propose_memory` or `request_human_approval`).
5. **Score (The Filter)**: If the LLM proposed a new memory via tools, the `ConfidenceScorer` independently reviews it. It mathematically scores the proposal `(0.0 - 1.0)`. If it scores `< 0.65` (e.g. it was just small talk), the memory is quietly discarded to prevent database bloat.
6. **Interrupt?**: If the LLM explicitly called `request_human_approval` (because the stakes felt too high), graph execution pauses here.
7. **Persist**: Any memory that passed the score node is pushed through the Policy Engine and saved to the relational database.
8. **Respond**: Final conversational response is piped back to the user.

---

## 4. The Memory Subsystem

Memories aren't just strings of text. They have a lifecycle, located in `app/memory/`.

### 1. Classification & Storage Format (`formatter.py`)
When a memory is proposed, the system forces the LLM to structure it optimally for vector search.
- **Rules/Policies** → Formatted as `key_value`
- **Facts/Tasks** → Formatted as strict `json`
- **Nuanced preferences** → Formatted as a rich `summary`

### 2. Policy Engine (`policy_engine.py`)
This evaluates the class of the memory.
- If it's `personal` or `session`, it marks it as `auto_save` (bypasses human approval).
- If it's `org` or `project`, it sets `retention_days` and marks it `pending_approval`. Pending memories DO NOT go to the vector store yet.

### 3. Vector Embedding (`vector_store.py`)
We wrap `mem0-ai`, pointing it locally to `ChromaDB`, and utilize **Azure OpenAI (`text-embedding-3-small`)**. 
**Crucial Note for Future Devs:** Due to Pydantic validation quirks in Mem0 versions `0.1.2x`, when dynamically calling Azure OpenAI embeddings, the configuration dictionary *must* supply both `azure_kwargs` AND a redundant `model` key at the root level, otherwise the underlying OpenAI python client will crash when `.create()` is invoked.

---

## 5. Background & Real-Time Tasks

To ensure the chat feels snappy while heavy indexing happens, we decouple work.

### Socket.IO (`app/realtime/socket_manager.py`)
From the moment `app/chat/router.py` initiates the LangGraph agent, the `emit()` helper sends websocket events (`agent_step`, `tool_call`, `memory_proposal`) directly to the active `conversation_id` channel. The React frontend consumes this to render the live "Thinking..." UI.

### Celery (`app/tasks/`)
- **`summarize_session`**: When a user clicks "End Session", Celery downloads the entire chat history in the background, extracts macro-takeaways, and injects a `session` class memory into the graph.
- **`check_proactive_relevance`**: Triggers silently on every chat payload. It peeks at the vector store conceptually. If it finds an incredibly strong match to a past memory, it pushes a socket event forcing the UI to display a glowing "Proactive Context" card above the chat.
- **Nightly Consolidation** (Cron): Mem0 naturally fractures memories if the boss repeats themselves on different days. Once a night, Celery merges highly overlapping `personal` vectors.
