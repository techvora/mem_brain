from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import User
from app.schemas import (
    MemoryCreate, MemoryUpdate, MemoryOut, MemoryOutExecutive,
    ApproveMemoryRequest, AuditLogOut,
)
from app.auth.dependencies import get_current_user, require_role
from app.memory.vector_store import vector_store
import app.memory.service as memory_service

router = APIRouter(prefix="/memories", tags=["memories"])



@router.post("", response_model=MemoryOut)
async def create_memory(
    data: MemoryCreate,
    current_user: User = Depends(require_role("executive")),
    db: AsyncSession = Depends(get_db),
):
    mem = await memory_service.create_memory(db, data, current_user.id)
    if mem.approval_status in ("auto_saved", "approved"):
        mem0_id = await vector_store.index_memory(
            memory_id=mem.id,
            title=mem.title,
            canonical_summary=mem.canonical_summary,
            memory_class=mem.memory_class,
            visibility_scope=mem.visibility_scope,
            project_id=mem.project_id,
            owner_id=mem.owner_id,
            approval_status=mem.approval_status
        )
        mem.mem0_memory_id = mem0_id
        await db.commit()
        await db.refresh(mem)
        await memory_service.write_audit(db, mem.id, "vector_indexed", current_user.id)
    return MemoryOut.model_validate(mem)


@router.get("", response_model=list)
async def list_memories(
    memory_class: str = None,
    approval_status: str = None,
    project_id: str = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    memories = await memory_service.get_memories(
        db,
        role=current_user.role,
        user_id=current_user.id,
        project_id=project_id,
        memory_class=memory_class,
        approval_status=approval_status,
    )
    if current_user.role == "executive":
        return [MemoryOutExecutive.model_validate(m) for m in memories]
    return [MemoryOut.model_validate(m) for m in memories]


@router.get("/pending", response_model=list[MemoryOut])
async def list_pending(
    current_user: User = Depends(require_role("executive", "chief_of_staff")),
    db: AsyncSession = Depends(get_db),
):
    memories = await memory_service.get_pending(db)
    return [MemoryOut.model_validate(m) for m in memories]


@router.patch("/{memory_id}/approve", response_model=MemoryOut)
async def approve_memory(
    memory_id: str,
    data: ApproveMemoryRequest,
    current_user: User = Depends(require_role("executive", "chief_of_staff")),
    db: AsyncSession = Depends(get_db),
):
    mem = await memory_service.approve_memory(db, memory_id, data.visibility_scope, current_user.id, data.memory_class)
    if not mem:
        raise HTTPException(status_code=404, detail="Memory not found")
    mem0_id = await vector_store.index_memory(
        memory_id=mem.id,
        title=mem.title,
        canonical_summary=mem.canonical_summary,
        memory_class=mem.memory_class,
        visibility_scope=mem.visibility_scope,
        project_id=mem.project_id,
        owner_id=mem.owner_id,
        approval_status=mem.approval_status
    )
    mem.mem0_memory_id = mem0_id
    await db.commit()
    await db.refresh(mem)
    await memory_service.write_audit(db, mem.id, "vector_indexed", current_user.id)
    return MemoryOut.model_validate(mem)


@router.patch("/{memory_id}/reject", response_model=MemoryOut)
async def reject_memory(
    memory_id: str,
    current_user: User = Depends(require_role("executive", "chief_of_staff")),
    db: AsyncSession = Depends(get_db),
):
    mem = await memory_service.reject_memory(db, memory_id, current_user.id)
    if not mem:
        raise HTTPException(status_code=404, detail="Memory not found")
    if mem.mem0_memory_id:
        await vector_store.remove_memory(mem.mem0_memory_id)
        await memory_service.write_audit(db, mem.id, "vector_removed", current_user.id)
    return MemoryOut.model_validate(mem)


@router.patch("/{memory_id}", response_model=MemoryOut)
async def edit_memory(
    memory_id: str,
    data: MemoryUpdate,
    current_user: User = Depends(require_role("executive")),
    db: AsyncSession = Depends(get_db),
):
    mem = await memory_service.edit_memory(db, memory_id, data, current_user.id)
    if not mem:
        raise HTTPException(status_code=404, detail="Memory not found")
    if mem.mem0_memory_id and mem.approval_status in ("approved", "auto_saved"):
        await vector_store.update_memory(
            mem.mem0_memory_id,
            f"{mem.title}. {mem.canonical_summary}",
            metadata={
                "memory_id": mem.id,
                "memory_class": mem.memory_class,
                "visibility_scope": mem.visibility_scope,
                "project_id": mem.project_id or "",
                "owner_id": mem.owner_id,
                "approval_status": mem.approval_status,
            }
        )
    return MemoryOut.model_validate(mem)


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    current_user: User = Depends(require_role("executive")),
    db: AsyncSession = Depends(get_db),
):
    mem = await memory_service.soft_delete_memory(db, memory_id, current_user.id)
    if not mem:
        raise HTTPException(status_code=404, detail="Memory not found")
    if mem.mem0_memory_id:
        await vector_store.remove_memory(mem.mem0_memory_id)
        await memory_service.write_audit(db, mem.id, "vector_removed", current_user.id)
    return {"deleted": True}


@router.get("/{memory_id}/audit", response_model=list[AuditLogOut])
async def get_audit(
    memory_id: str,
    current_user: User = Depends(require_role("executive", "chief_of_staff")),
    db: AsyncSession = Depends(get_db),
):
    entries = await memory_service.get_audit_log(db, memory_id)
    return [AuditLogOut.model_validate(e) for e in entries]
