from uuid import uuid4
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import Project, User


async def create_project(db: AsyncSession, name: str, description: str, created_by: str) -> Project:
    project = Project(
        id=str(uuid4()),
        name=name,
        description=description,
        created_by=created_by,
        member_ids=[created_by],
        created_at=datetime.utcnow(),
    )
    db.add(project)

    # Also update the creator's user record
    result = await db.execute(select(User).where(User.id == created_by))
    creator = result.scalar_one_or_none()
    if creator:
        p_ids = list(creator.project_ids or [])
        if project.id not in p_ids:
            p_ids.append(project.id)
            creator.project_ids = p_ids

    await db.commit()
    await db.refresh(project)
    return project


async def get_projects(db: AsyncSession, role: str, user_id: str) -> list[Project]:
    stmt = select(Project)
    result = await db.execute(stmt)
    projects = result.scalars().all()

    if role == "executive":
        return projects

    # Non-executives only see projects where they are a member
    return [p for p in projects if user_id in (p.member_ids or [])]


async def add_member(db: AsyncSession, project_id: str, user_id: str, added_by: str) -> Project:
    # Check project
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        return None

    # Check user
    u_res = await db.execute(select(User).where(User.id == user_id))
    user = u_res.scalar_one_or_none()
    if not user:
        return None

    members = list(project.member_ids or [])
    if user_id not in members:
        members.append(user_id)
        project.member_ids = members

    p_ids = list(user.project_ids or [])
    if project_id not in p_ids:
        p_ids.append(project_id)
        user.project_ids = p_ids

    await db.commit()
    await db.refresh(project)
    return project


async def remove_member(db: AsyncSession, project_id: str, user_id: str, removed_by: str) -> Project:
    # Check project
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        return None

    # Check user
    u_res = await db.execute(select(User).where(User.id == user_id))
    user = u_res.scalar_one_or_none()

    members = list(project.member_ids or [])
    if user_id in members:
        members.remove(user_id)
        project.member_ids = members

    if user:
        p_ids = list(user.project_ids or [])
        if project_id in p_ids:
            p_ids.remove(project_id)
            user.project_ids = p_ids

    await db.commit()
    await db.refresh(project)
    return project
