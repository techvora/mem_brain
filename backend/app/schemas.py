from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from enum import Enum


class Role(str, Enum):
    executive = "executive"
    chief_of_staff = "chief_of_staff"
    assistant = "assistant"
    guest = "guest"


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: Role


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: Role
    project_ids: List[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class TokenData(BaseModel):
    user_id: str
    role: str
    name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ── Memory schemas ────────────────────────────────────────────────────────────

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
    visibility_scope: Optional[List[str]] = None


class ApproveMemoryRequest(BaseModel):
    visibility_scope: List[str]  # roles: executive|chief_of_staff|assistant|guest
    memory_class: Optional[MemoryClass] = None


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
    """Executive view — also shows raw_content."""
    raw_content: str


class AuditLogOut(BaseModel):
    id: str
    memory_id: str
    event_type: str
    performed_by: str
    timestamp: datetime
    metadata_: dict
    model_config = {"from_attributes": True}


# ── Project schemas ───────────────────────────────────────────────────────────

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


