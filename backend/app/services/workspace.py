from __future__ import annotations
from datetime import datetime
from typing import Optional, List, Tuple
from uuid import UUID
import asyncio
import json

from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.cache import cache_delete_pattern, cache_get, cache_set, cache_delete
from app.events import (
    publish_event,
    TaskCreatedEvent, TaskCreatedPayload,
    TaskUpdatedEvent, TaskUpdatedPayload,
    TaskCompletedEvent, TaskCompletedPayload,
)
from app.models.workspace import (
    Workspace, WorkspaceMember, Project, Task, AuditLog,
    WorkspaceRole, TaskStatus,
)
from app.models.user import User
from app.schemas.workspace import (
    WorkspaceCreate, WorkspaceUpdate,
    ProjectCreate, ProjectUpdate,
    TaskCreate, TaskUpdate,
)

WORKSPACE_CACHE_TTL = 60  # seconds — short TTL since audit logging means writes are frequent-ish
PROJECT_LIST_CACHE_TTL = 30  # seconds — shorter than workspace detail since this list changes more often
# Module-level: capture the main event loop at import time (runs in main thread)
_main_loop: asyncio.AbstractEventLoop = None

def _set_main_loop(loop: asyncio.AbstractEventLoop):
    global _main_loop
    _main_loop = loop

def _get_main_loop() -> asyncio.AbstractEventLoop:
    if _main_loop is None:
        raise RuntimeError("Main event loop not registered. Call _set_main_loop() at startup.")
    return _main_loop


def _audit(db, user_id, entity_type, entity_id, action, changes=None, ip=None):
    log = AuditLog(
        user_id=user_id,
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        changes=json.dumps(changes) if changes else None,
        ip_address=ip,
    )
    db.add(log)


def get_member_or_403(db: Session, workspace_id: UUID, user_id: UUID) -> WorkspaceMember:
    member = db.query(WorkspaceMember).filter(
        WorkspaceMember.workspace_id == workspace_id,
        WorkspaceMember.user_id == user_id,
    ).first()
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="You are not a member of this workspace")
    return member


def require_role(member: WorkspaceMember, *roles: WorkspaceRole) -> None:
    if member.role not in roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail=f"Required role: {[r.value for r in roles]}")


# ── Workspace ─────────────────────────────────────────────────────────────────

def create_workspace(db: Session, data: WorkspaceCreate,
                     current_user: User, ip=None) -> Workspace:
    if db.query(Workspace).filter(Workspace.slug == data.slug).first():
        raise HTTPException(status_code=409,
                            detail="A workspace with this slug already exists")
    workspace = Workspace(name=data.name, slug=data.slug,
                          description=data.description)
    db.add(workspace)
    db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id,
                           user_id=current_user.id,
                           role=WorkspaceRole.owner))
    _audit(db, current_user.id, "workspace", workspace.id, "created",
           {"name": data.name, "slug": data.slug}, ip)
    db.commit()
    db.refresh(workspace)
    return workspace


def list_user_workspaces(db: Session, user_id: UUID,
                         page: int = 1, page_size: int = 20) -> Tuple[List, int]:
    query = (db.query(Workspace)
               .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
               .filter(WorkspaceMember.user_id == user_id, Workspace.is_active == True))
    total = query.count()
    items = query.order_by(Workspace.created_at.desc()) \
                 .offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def get_workspace_by_slug(db: Session, slug: str, current_user: User) -> dict:
    cache_key = f"workspace:slug:{slug}"
    cached = cache_get(cache_key)
    if cached:
        # Cache hit still requires a live membership check — never let caching
        # bypass authorization.
        get_member_or_403(db, UUID(cached["id"]), current_user.id)
        return cached

    workspace = db.query(Workspace).filter(
        Workspace.slug == slug, Workspace.is_active == True).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    get_member_or_403(db, workspace.id, current_user.id)

    members = db.query(WorkspaceMember).filter(
        WorkspaceMember.workspace_id == workspace.id).all()

    data = {
        "id": str(workspace.id),
        "name": workspace.name,
        "slug": workspace.slug,
        "description": workspace.description,
        "is_active": workspace.is_active,
        "created_at": workspace.created_at,
        "updated_at": workspace.updated_at,
        "members": [
            {
                "id": str(m.id),
                "user_id": str(m.user_id),
                "role": m.role.value,
                "joined_at": m.joined_at,
            }
            for m in members
        ],
    }

    cache_set(cache_key, data, ttl_seconds=WORKSPACE_CACHE_TTL)
    return data


def update_workspace(db: Session, workspace_id: UUID, data: WorkspaceUpdate,
                     current_user: User, ip=None) -> Workspace:
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    member = get_member_or_403(db, workspace_id, current_user.id)
    require_role(member, WorkspaceRole.owner, WorkspaceRole.admin)
    changes = {}
    for field, value in data.model_dump(exclude_unset=True).items():
        changes[field] = {"old": getattr(workspace, field), "new": value}
        setattr(workspace, field, value)
    workspace.updated_at = datetime.utcnow()
    _audit(db, current_user.id, "workspace", workspace_id, "updated", changes, ip)
    db.commit()
    db.refresh(workspace)
    cache_delete(f"workspace:slug:{workspace.slug}")
    return workspace


def delete_workspace(db: Session, workspace_id: UUID,
                     current_user: User, ip=None) -> None:
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    member = get_member_or_403(db, workspace_id, current_user.id)
    require_role(member, WorkspaceRole.owner)
    workspace.is_active = False
    workspace.updated_at = datetime.utcnow()
    _audit(db, current_user.id, "workspace", workspace_id, "deleted", None, ip)
    db.commit()
    cache_delete(f"workspace:slug:{workspace.slug}")


def add_member(db: Session, workspace_id: UUID, target_user: User,
               role: WorkspaceRole, current_user: User, ip=None) -> WorkspaceMember:
    member = get_member_or_403(db, workspace_id, current_user.id)
    require_role(member, WorkspaceRole.owner, WorkspaceRole.admin)
    if db.query(WorkspaceMember).filter(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == target_user.id).first():
        raise HTTPException(status_code=409, detail="User is already a member")
    new_member = WorkspaceMember(workspace_id=workspace_id,
                                 user_id=target_user.id, role=role)
    db.add(new_member)
    _audit(db, current_user.id, "workspace_member", workspace_id, "member_added",
           {"user_id": str(target_user.id), "role": role.value}, ip)
    db.commit()
    db.refresh(new_member)

    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    cache_delete(f"workspace:slug:{workspace.slug}")

    return new_member


# ── Project ───────────────────────────────────────────────────────────────────

def create_project(db: Session, workspace_id: UUID, data: ProjectCreate,
                   current_user: User, ip=None) -> Project:
    get_member_or_403(db, workspace_id, current_user.id)
    project = Project(workspace_id=workspace_id, name=data.name,
                      description=data.description, created_by=current_user.id)
    db.add(project)
    db.flush()
    _audit(db, current_user.id, "project", project.id, "created",
           {"name": data.name}, ip)
    db.commit()
    db.refresh(project)
    cache_delete_pattern(f"projects:{workspace_id}:*")
    return project


def list_projects(db: Session, workspace_id: UUID, current_user: User,
                  include_archived: bool = False,
                  page: int = 1, page_size: int = 20) -> Tuple[List, int]:
    get_member_or_403(db, workspace_id, current_user.id)

    cache_key = f"projects:{workspace_id}:page{page}:size{page_size}:archived{include_archived}"
    cached = cache_get(cache_key)
    if cached:
        return cached["items"], cached["total"]

    query = db.query(Project).filter(Project.workspace_id == workspace_id)
    if not include_archived:
        query = query.filter(Project.is_archived == False)
    total = query.count()
    items = query.order_by(Project.created_at.desc()) \
                 .offset((page - 1) * page_size).limit(page_size).all()

    # Serialize to plain dicts for caching — ORM objects aren't JSON-serializable
    serialized = [
        {
            "id": str(p.id),
            "workspace_id": str(p.workspace_id),
            "name": p.name,
            "description": p.description,
            "is_archived": p.is_archived,
            "created_by": str(p.created_by) if p.created_by else None,
            "created_at": p.created_at,
            "updated_at": p.updated_at,
        }
        for p in items
    ]
    cache_set(cache_key, {"items": serialized, "total": total}, ttl_seconds=PROJECT_LIST_CACHE_TTL)

    return items, total


def get_project(db: Session, workspace_id: UUID, project_id: UUID,
                current_user: User) -> Project:
    get_member_or_403(db, workspace_id, current_user.id)
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.workspace_id == workspace_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def update_project(db: Session, workspace_id: UUID, project_id: UUID,
                   data: ProjectUpdate, current_user: User, ip=None) -> Project:
    project = get_project(db, workspace_id, project_id, current_user)
    member = get_member_or_403(db, workspace_id, current_user.id)
    require_role(member, WorkspaceRole.owner, WorkspaceRole.admin)
    changes = {}
    for field, value in data.model_dump(exclude_unset=True).items():
        changes[field] = {"old": getattr(project, field), "new": value}
        setattr(project, field, value)
    project.updated_at = datetime.utcnow()
    _audit(db, current_user.id, "project", project_id, "updated", changes, ip)
    db.commit()
    db.refresh(project)
    cache_delete_pattern(f"projects:{workspace_id}:*")
    return project


def delete_project(db: Session, workspace_id: UUID, project_id: UUID,
                   current_user: User, ip=None) -> None:
    project = get_project(db, workspace_id, project_id, current_user)
    member = get_member_or_403(db, workspace_id, current_user.id)
    require_role(member, WorkspaceRole.owner, WorkspaceRole.admin)
    db.delete(project)
    _audit(db, current_user.id, "project", project_id, "deleted", None, ip)
    db.commit()
    cache_delete_pattern(f"projects:{workspace_id}:*")


# ── Task ──────────────────────────────────────────────────────────────────────

async def create_task(db: Session, workspace_id: UUID, project_id: UUID,
                data: TaskCreate, current_user: User, ip=None) -> Task:
    project = get_project(db, workspace_id, project_id, current_user)
    task = Task(project_id=project.id, title=data.title,
                description=data.description, status=data.status,
                priority=data.priority, assignee_id=data.assignee_id,
                created_by=current_user.id, position=data.position,
                due_date=data.due_date)
    db.add(task)
    db.flush()
    _audit(db, current_user.id, "task", task.id, "created",
           {"title": data.title, "project_id": str(project_id)}, ip)
    db.commit()
    db.refresh(task)

    await publish_event(TaskCreatedEvent(
        payload=TaskCreatedPayload(
            task_id=str(task.id),
            project_id=str(task.project_id),
            workspace_id=str(workspace_id),
            title=task.title,
            status=task.status.value,
            priority=task.priority.value,
            created_by=str(current_user.id),
            assignee_id=str(task.assignee_id) if task.assignee_id else None,
            due_date=task.due_date,
        )
    ))

    return task


def list_tasks(db: Session, workspace_id: UUID, project_id: UUID,
               current_user: User, status: Optional[TaskStatus] = None,
               assignee_id: Optional[UUID] = None,
               page: int = 1, page_size: int = 50) -> Tuple[List, int]:
    get_project(db, workspace_id, project_id, current_user)
    query = db.query(Task).filter(Task.project_id == project_id)
    if status:
        query = query.filter(Task.status == status)
    if assignee_id:
        query = query.filter(Task.assignee_id == assignee_id)
    total = query.count()
    items = query.order_by(Task.position.asc(), Task.created_at.asc()) \
                 .offset((page - 1) * page_size).limit(page_size).all()
    return items, total


def get_task(db: Session, workspace_id: UUID, project_id: UUID,
             task_id: UUID, current_user: User) -> Task:
    get_project(db, workspace_id, project_id, current_user)
    task = db.query(Task).filter(
        Task.id == task_id, Task.project_id == project_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


async def update_task(db: Session, workspace_id: UUID, project_id: UUID,
                task_id: UUID, data: TaskUpdate,
                current_user: User, ip=None) -> Task:
    task = get_task(db, workspace_id, project_id, task_id, current_user)
    changes = {}
    for field, value in data.model_dump(exclude_unset=True).items():
        changes[field] = {"old": str(getattr(task, field)), "new": str(value)}
        setattr(task, field, value)

    just_completed = False
    if data.status == TaskStatus.done and task.completed_at is None:
        task.completed_at = datetime.utcnow()
        just_completed = True
    elif data.status and data.status != TaskStatus.done:
        task.completed_at = None

    task.updated_at = datetime.utcnow()
    _audit(db, current_user.id, "task", task_id, "updated", changes, ip)
    db.commit()
    db.refresh(task)

    await publish_event(TaskUpdatedEvent(
        payload=TaskUpdatedPayload(
            task_id=str(task.id),
            project_id=str(task.project_id),
            workspace_id=str(workspace_id),
            updated_by=str(current_user.id),
            changes=changes,
        )
    ))

    if just_completed:
        await publish_event(TaskCompletedEvent(
            payload=TaskCompletedPayload(
                task_id=str(task.id),
                project_id=str(task.project_id),
                workspace_id=str(workspace_id),
                title=task.title,
                completed_by=str(current_user.id),
                completed_at=task.completed_at,
                assignee_id=str(task.assignee_id) if task.assignee_id else None,
            )
        ))

    return task


def delete_task(db: Session, workspace_id: UUID, project_id: UUID,
                task_id: UUID, current_user: User, ip=None) -> None:
    task = get_task(db, workspace_id, project_id, task_id, current_user)
    db.delete(task)
    _audit(db, current_user.id, "task", task_id, "deleted", None, ip)
    db.commit()