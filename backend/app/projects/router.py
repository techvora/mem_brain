from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models import User
from app.schemas import ProjectCreate, ProjectOut, AddMemberRequest
from app.auth.dependencies import get_current_user, require_role
from app.projects.service import create_project, get_projects, add_member, remove_member

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectOut)
async def create_new_project(
    data: ProjectCreate,
    current_user: User = Depends(require_role("executive")),
    db: AsyncSession = Depends(get_db),
):
    project = await create_project(db, data.name, data.description, current_user.id)
    return ProjectOut.model_validate(project)


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    projects = await get_projects(db, current_user.role, current_user.id)
    return [ProjectOut.model_validate(p) for p in projects]


@router.post("/{project_id}/members", response_model=ProjectOut)
async def add_project_member(
    project_id: str,
    data: AddMemberRequest,
    current_user: User = Depends(require_role("executive", "chief_of_staff")),
    db: AsyncSession = Depends(get_db),
):
    project = await add_member(db, project_id, data.user_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Project or user not found")
    return ProjectOut.model_validate(project)


@router.delete("/{project_id}/members/{user_id}", response_model=ProjectOut)
async def remove_project_member(
    project_id: str,
    user_id: str,
    current_user: User = Depends(require_role("executive", "chief_of_staff")),
    db: AsyncSession = Depends(get_db),
):
    project = await remove_member(db, project_id, user_id, current_user.id)
    if not project:
        raise HTTPException(status_code=404, detail="Project or user not found")
    return ProjectOut.model_validate(project)
