"""
SwachhLoop SI — Task Repository
==================================
All database operations for cleaning_tasks.
"""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.task import CleaningTask, TaskStatus


async def create_task(
    db: AsyncSession,
    complaint_id: int,
    assigned_to: int | None = None,
    assigned_by: int | None = None,
    notes: str | None = None,
    before_image_url: str | None = None,
) -> CleaningTask:
    task = CleaningTask(
        complaint_id=complaint_id,
        assigned_to=assigned_to,
        assigned_by=assigned_by,
        status=TaskStatus.PENDING,
        notes=notes,
        before_image_url=before_image_url,
        assigned_at=datetime.now(timezone.utc) if assigned_to else None,
    )
    db.add(task)
    await db.flush()
    await db.refresh(task)
    return task


async def get_task_by_id(
    db: AsyncSession, task_id: int, load_complaint: bool = True
) -> CleaningTask | None:
    stmt = select(CleaningTask).where(CleaningTask.id == task_id)
    if load_complaint:
        stmt = stmt.options(selectinload(CleaningTask.complaint))
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_tasks(
    db: AsyncSession,
    cleaner_id: int | None = None,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[CleaningTask]:
    stmt = (
        select(CleaningTask)
        .options(selectinload(CleaningTask.complaint))
        .order_by(CleaningTask.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if cleaner_id is not None:
        stmt = stmt.where(CleaningTask.assigned_to == cleaner_id)
    if status is not None:
        stmt = stmt.where(CleaningTask.status == status.upper())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def update_task_status(
    db: AsyncSession, task_id: int, new_status: TaskStatus, actor_id: int | None = None
) -> CleaningTask | None:
    task = await get_task_by_id(db, task_id, load_complaint=False)
    if task is None:
        return None
    task.status = new_status
    if new_status == TaskStatus.COMPLETED:
        task.completed_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(task)
    return task


async def reopen_task(db: AsyncSession, task: CleaningTask) -> None:
    """Send finished work back to the same cleaner, discarding the old proof."""
    task.status = TaskStatus.IN_PROGRESS
    task.after_image_url = None
    task.after_extra_image_url = None
    task.completed_at = None
    await db.flush()
    await db.refresh(task)


async def reassign_task(
    db: AsyncSession, task: CleaningTask, cleaner_id: int, assigned_by: int
) -> None:
    """Give the task to a cleaner as fresh work."""
    task.assigned_to = cleaner_id
    task.assigned_by = assigned_by
    task.assigned_at = datetime.now(timezone.utc)
    task.status = TaskStatus.PENDING
    task.after_image_url = None
    task.after_extra_image_url = None
    task.completed_at = None
    await db.flush()
    await db.refresh(task)


async def update_task_after_image(
    db: AsyncSession, task_id: int, after_image_url: str, after_extra_image_url: str | None = None
) -> CleaningTask | None:
    task = await get_task_by_id(db, task_id, load_complaint=False)
    if task is None:
        return None
    task.after_image_url = after_image_url
    task.after_extra_image_url = after_extra_image_url
    await db.flush()
    await db.refresh(task)
    return task


async def get_task_by_complaint_id(
    db: AsyncSession, complaint_id: int
) -> CleaningTask | None:
    result = await db.execute(
        select(CleaningTask).where(CleaningTask.complaint_id == complaint_id)
    )
    return result.scalar_one_or_none()
