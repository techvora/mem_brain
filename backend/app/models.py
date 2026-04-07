from datetime import datetime
from uuid import uuid4
from sqlalchemy import String, Text, JSON, DateTime, Float, Integer, Boolean
from sqlalchemy.orm import mapped_column, Mapped
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)  # executive|chief_of_staff|assistant|guest
    project_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String, nullable=False)
    member_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Memory(Base):
    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    memory_class: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_summary: Mapped[str] = mapped_column(Text, nullable=False)
    storage_format: Mapped[str] = mapped_column(String, nullable=False)  # summary|json|key_value
    formatted_content: Mapped[str] = mapped_column(Text, nullable=False)
    linked_entities: Mapped[list] = mapped_column(JSON, default=list)
    project_id: Mapped[str] = mapped_column(String, nullable=True)
    owner_id: Mapped[str] = mapped_column(String, nullable=False)
    visibility_scope: Mapped[list] = mapped_column(JSON, default=list)  # list of roles
    source_conversation_id: Mapped[str] = mapped_column(String, nullable=True)
    created_by: Mapped[str] = mapped_column(String, nullable=False)
    approval_status: Mapped[str] = mapped_column(String, nullable=False)  # auto_saved|pending_approval|approved|rejected
    approved_by: Mapped[str] = mapped_column(String, nullable=True)
    approved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    edit_history: Mapped[list] = mapped_column(JSON, default=list)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    deleted_by: Mapped[str] = mapped_column(String, nullable=True)
    chroma_doc_id: Mapped[str] = mapped_column(String, nullable=True)
    mem0_memory_id: Mapped[str] = mapped_column(String, nullable=True)
    audit_references: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    conversation_id: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="running")  # running|awaiting_human|completed|failed|cancelled
    agent_mode: Mapped[str] = mapped_column(String, nullable=False)  # executive|assistant
    current_step: Mapped[str] = mapped_column(String, nullable=True)
    step_count: Mapped[int] = mapped_column(Integer, default=0)
    max_steps: Mapped[int] = mapped_column(Integer, default=15)
    scratchpad: Mapped[str] = mapped_column(Text, nullable=True)
    tool_call_history: Mapped[list] = mapped_column(JSON, default=list)
    input_message: Mapped[str] = mapped_column(Text, nullable=False)
    final_response: Mapped[str] = mapped_column(Text, nullable=True)
    memory_proposals: Mapped[list] = mapped_column(JSON, default=list)
    retrieved_memories: Mapped[list] = mapped_column(JSON, default=list)
    interrupt_reason: Mapped[str] = mapped_column(String, nullable=True)
    interrupt_data: Mapped[dict] = mapped_column(JSON, nullable=True)
    langsmith_run_id: Mapped[str] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid4()))
    memory_id: Mapped[str] = mapped_column(String, nullable=False)
    event_type: Mapped[str] = mapped_column(String, nullable=False)
    # valid event_types: created|updated|approved|rejected|deleted|restored|
    #                    scope_changed|vector_indexed|vector_removed|
    #                    confidence_scored|agent_retrieved|agent_proposed
    performed_by: Mapped[str] = mapped_column(String, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
