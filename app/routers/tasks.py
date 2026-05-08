import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models.user import User, UserRole
from app.models.task import Task, TaskStatus, TaskPriority
from app.schemas.task import TaskCreate, TaskUpdate, TaskResponse
from app.core.dependencies import get_current_user
from app.core.pagination import PaginatedResponse, paginate
from app.services.cache import CacheService

router = APIRouter(prefix="/tasks", tags=["Tasks"])

UPLOAD_DIR = "uploads"
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "application/pdf"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def _scope_to_user(query, current_user: User):
    """Admins see all tasks; regular users only see their own."""
    if current_user.role != UserRole.ADMIN:
        query = query.where(Task.owner_id == current_user.id)
    return query


@router.get("/", response_model=PaginatedResponse[TaskResponse])
async def list_tasks(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    search: Optional[str] = Query(None, description="Search in task title"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List tasks with pagination, filtering, and full-text search.
    Results are cached in Redis (TTL = CACHE_TTL seconds).
    """
    cache_key = f"tasks:{current_user.id}:{page}:{per_page}:{status}:{priority}:{search}"
    if cached := await CacheService.get(cache_key):
        return cached

    base = select(Task).where(Task.deleted_at.is_(None))
    base = _scope_to_user(base, current_user)
    if status:
        base = base.where(Task.status == status)
    if priority:
        base = base.where(Task.priority == priority)
    if search:
        base = base.where(Task.title.ilike(f"%{search}%"))

    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar()
    result = await db.execute(base.order_by(Task.created_at.desc()).offset((page - 1) * per_page).limit(per_page))
    tasks = result.scalars().all()

    response = {"items": [TaskResponse.model_validate(t) for t in tasks], **paginate(total, page, per_page)}
    await CacheService.set(cache_key, response)
    return response


@router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(
    data: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a task. Triggers a Celery email notification in the background."""
    task = Task(**data.model_dump(), owner_id=current_user.id)
    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Invalidate this user's cached task lists
    await CacheService.delete_pattern(f"tasks:{current_user.id}:*")

    # Fire-and-forget background email via Celery
    try:
        from app.tasks.worker import notify_task_created
        notify_task_created.delay(task.id, current_user.email)
    except Exception:
        pass  # Celery not running — non-critical

    return task


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = _scope_to_user(
        select(Task).where(Task.id == task_id, Task.deleted_at.is_(None)),
        current_user,
    )
    task = (await db.execute(query)).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    data: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = _scope_to_user(
        select(Task).where(Task.id == task_id, Task.deleted_at.is_(None)),
        current_user,
    )
    task = (await db.execute(query)).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(task, field, value)
    await db.commit()
    await db.refresh(task)
    await CacheService.delete_pattern(f"tasks:{current_user.id}:*")
    return task


@router.delete("/{task_id}", status_code=204)
async def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Soft delete — sets deleted_at timestamp instead of physically removing the row.
    The row can be recovered by an admin if needed.
    """
    query = _scope_to_user(
        select(Task).where(Task.id == task_id, Task.deleted_at.is_(None)),
        current_user,
    )
    task = (await db.execute(query)).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    await CacheService.delete_pattern(f"tasks:{current_user.id}:*")


@router.post("/{task_id}/upload", response_model=TaskResponse)
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Attach a file (JPEG / PNG / PDF, max 5 MB) to a task."""
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported file type: {file.content_type}")

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB)")

    query = _scope_to_user(
        select(Task).where(Task.id == task_id, Task.deleted_at.is_(None)),
        current_user,
    )
    task = (await db.execute(query)).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    ext = (file.filename or "file").rsplit(".", 1)[-1]
    filepath = os.path.join(UPLOAD_DIR, f"{uuid.uuid4()}.{ext}")
    with open(filepath, "wb") as f:
        f.write(content)

    task.attachment_path = filepath
    await db.commit()
    await db.refresh(task)
    return task
