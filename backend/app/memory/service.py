from datetime import datetime
from typing import Optional
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import Memory, AuditLog
from app.schemas import MemoryCreate, MemoryUpdate
from app.memory.policy_engine import policy_engine
from app.memory.formatter import memory_formatter


async def write_audit(
    db: AsyncSession,
    memory_id: str,
    event_type: str,
    performed_by: str,
    metadata: dict = None,
) -> None:
    """Internal helper — always write an audit log entry for every memory mutation."""
    entry = AuditLog(
        id=str(uuid4()),
        memory_id=memory_id,
        event_type=event_type,
        performed_by=performed_by,
        metadata_=metadata or {},
    )
    db.add(entry)
    await db.commit()


async def create_memory(db: AsyncSession, data: MemoryCreate, created_by: str) -> Memory:
    """Format → policy classify → save → audit."""
    # 1. LLM format
    fmt = await memory_formatter.format(data.memory_class.value, data.raw_content)

    # 2. Policy decision
    decision = policy_engine.classify(
        memory_class=data.memory_class.value,
        content=data.raw_content,
        linked_entities=data.linked_entities,
    )
    approval_status = (
        "auto_saved" if decision.action == "auto_save" else "pending_approval"
    )

    mem = Memory(
        id=str(uuid4()),
        memory_class=data.memory_class.value,
        title=data.title,
        raw_content=data.raw_content,
        canonical_summary=fmt.canonical_summary,
        storage_format=fmt.storage_format,
        formatted_content=fmt.formatted_content,
        linked_entities=data.linked_entities,
        project_id=data.project_id,
        owner_id=created_by,
        created_by=created_by,
        source_conversation_id=data.source_conversation_id,
        approval_status=approval_status,
        visibility_scope=[],
        confidence_score=0.0,
        edit_history=[],
    )
    db.add(mem)
    await db.commit()
    await db.refresh(mem)

    await write_audit(db, mem.id, "created", created_by, {"policy": decision.reason})
    return mem


async def get_memories(
    db: AsyncSession,
    role: str,
    user_id: str,
    project_id: str = None,
    memory_class: str = None,
    approval_status: str = None,
) -> list[Memory]:
    stmt = select(Memory).where(Memory.is_deleted == False)  # noqa: E712

    if role != "executive":
        stmt = stmt.where(
            Memory.approval_status.in_(["approved", "auto_saved"])
        )

    if project_id:
        stmt = stmt.where(Memory.project_id == project_id)

    if memory_class:
        stmt = stmt.where(Memory.memory_class == memory_class)

    if approval_status:
        stmt = stmt.where(Memory.approval_status == approval_status)

    result = await db.execute(stmt)
    memories = result.scalars().all()

    # RBAC filter — non-executives only see memories where their role is in visibility_scope
    if role != "executive":
        memories = [m for m in memories if role in (m.visibility_scope or [])]

    return memories


async def get_pending(db: AsyncSession) -> list[Memory]:
    stmt = select(Memory).where(
        Memory.approval_status == "pending_approval",
        Memory.is_deleted == False,  # noqa: E712
    )
    result = await db.execute(stmt)
    return result.scalars().all()


async def approve_memory(
    db: AsyncSession,
    memory_id: str,
    visibility_scope: list,
    approved_by: str,
    memory_class: Optional[str] = None,
) -> Memory:
    result = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = result.scalar_one_or_none()
    if not mem:
        return None
    mem.approval_status = "approved"
    mem.approved_by = approved_by
    mem.approved_at = datetime.utcnow()
    mem.visibility_scope = visibility_scope
    if memory_class:
        mem.memory_class = memory_class
    await db.commit()
    await db.refresh(mem)
    await write_audit(db, memory_id, "approved", approved_by, {
        "visibility_scope": visibility_scope,
        "memory_class": memory_class or mem.memory_class
    })
    return mem


async def reject_memory(db: AsyncSession, memory_id: str, rejected_by: str) -> Memory:
    result = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = result.scalar_one_or_none()
    if not mem:
        return None
    mem.approval_status = "rejected"
    await db.commit()
    await db.refresh(mem)
    await write_audit(db, memory_id, "rejected", rejected_by)
    return mem


async def edit_memory(
    db: AsyncSession,
    memory_id: str,
    update: MemoryUpdate,
    edited_by: str,
) -> Memory:
    result = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = result.scalar_one_or_none()
    if not mem:
        return None
    now = datetime.utcnow().isoformat()
    history = list(mem.edit_history or [])

    if update.title and update.title != mem.title:
        history.append({"ts": now, "by": edited_by, "field": "title",
                        "before": mem.title, "after": update.title})
        mem.title = update.title

    if update.canonical_summary and update.canonical_summary != mem.canonical_summary:
        history.append({"ts": now, "by": edited_by, "field": "canonical_summary",
                        "before": mem.canonical_summary, "after": update.canonical_summary})
        mem.canonical_summary = update.canonical_summary

    if update.visibility_scope is not None and update.visibility_scope != mem.visibility_scope:
        history.append({"ts": now, "by": edited_by, "field": "visibility_scope",
                        "before": list(mem.visibility_scope or []), "after": list(update.visibility_scope)})
        mem.visibility_scope = update.visibility_scope

    mem.edit_history = history
    await db.commit()
    await db.refresh(mem)
    await write_audit(db, memory_id, "updated", edited_by, {"fields_changed": [h["field"] for h in history]})
    return mem


async def soft_delete_memory(db: AsyncSession, memory_id: str, deleted_by: str) -> Memory:
    result = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = result.scalar_one_or_none()
    if not mem:
        return None
    mem.is_deleted = True
    mem.deleted_at = datetime.utcnow()
    mem.deleted_by = deleted_by
    await db.commit()
    await db.refresh(mem)
    await write_audit(db, memory_id, "deleted", deleted_by)
    return mem


async def get_audit_log(db: AsyncSession, memory_id: str) -> list[AuditLog]:
    stmt = select(AuditLog).where(AuditLog.memory_id == memory_id).order_by(AuditLog.timestamp)
    result = await db.execute(stmt)
    return result.scalars().all()
