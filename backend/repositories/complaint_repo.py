"""
SwachhLoop SI — Complaint Repository
=======================================
All database operations related to the complaints table.
"""

from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.models.complaint import Complaint, ComplaintPriority, ComplaintStatus
from backend.models.task import CleaningTask

_EVERYTHING_SHOWN = (
    selectinload(Complaint.citizen),
    selectinload(Complaint.rechecks),
    selectinload(Complaint.task).selectinload(CleaningTask.assigned_cleaner),
)


async def create_complaint(
    db: AsyncSession,
    citizen_id: int,
    title: str | None = None,
    description: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    location_label: str | None = None,
    waste_type: str | None = None,
    priority: ComplaintPriority = ComplaintPriority.MEDIUM,
    image_url: str | None = None,
    extra_image_url: str | None = None,
    waste_confidence: float | None = None,
    due_at: datetime | None = None,
) -> Complaint:
    complaint = Complaint(
        citizen_id=citizen_id,
        title=title,
        description=description,
        latitude=latitude,
        longitude=longitude,
        location_label=location_label,
        waste_type=waste_type,
        priority=priority,
        image_url=image_url,
        extra_image_url=extra_image_url,
        status=ComplaintStatus.SUBMITTED,
        waste_confidence=waste_confidence,
        due_at=due_at,
    )
    db.add(complaint)
    await db.flush()
    await db.refresh(complaint)
    return complaint


async def get_complaint_by_id(
    db: AsyncSession, complaint_id: int, load_citizen: bool = True
) -> Complaint | None:
    stmt = select(Complaint).where(Complaint.id == complaint_id)
    if load_citizen:
        stmt = stmt.options(*_EVERYTHING_SHOWN)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_complaints(
    db: AsyncSession,
    citizen_id: int | None = None,
    status: str | None = None,
    priority: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Complaint]:
    stmt = (
        select(Complaint)
        .options(*_EVERYTHING_SHOWN)
        .order_by(Complaint.reported_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if citizen_id is not None:
        stmt = stmt.where(Complaint.citizen_id == citizen_id)
    if status is not None:
        stmt = stmt.where(Complaint.status == status.upper())
    if priority is not None:
        stmt = stmt.where(Complaint.priority == priority.upper())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_complaints_needing_attention(
    db: AsyncSession, limit: int = 100, offset: int = 0
) -> list[Complaint]:
    """Open reports that are overdue, reopened, escalated or critical; most urgent deadline first."""
    result = await db.execute(
        select(Complaint)
        .options(*_EVERYTHING_SHOWN)
        .where(
            Complaint.status != ComplaintStatus.RESOLVED,
            or_(
                Complaint.status == ComplaintStatus.ESCALATED,
                Complaint.priority == ComplaintPriority.CRITICAL,
                Complaint.due_at <= datetime.now(timezone.utc),
                Complaint.reopened_count > 0,
            ),
        )
        .order_by(Complaint.due_at.is_(None), Complaint.due_at, Complaint.id)
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


async def count_overdue(db: AsyncSession) -> int:
    return await db.scalar(
        select(func.count(Complaint.id)).where(
            Complaint.status != ComplaintStatus.RESOLVED,
            Complaint.due_at <= datetime.now(timezone.utc),
        )
    ) or 0


async def get_complaints_for_cleaner(
    db: AsyncSession,
    cleaner_id: int,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Complaint]:
    """Retrieve only complaints assigned to the specific cleaner."""
    stmt = (
        select(Complaint)
        .join(CleaningTask, CleaningTask.complaint_id == Complaint.id)
        .where(CleaningTask.assigned_to == cleaner_id)
        .options(*_EVERYTHING_SHOWN)
        .order_by(Complaint.reported_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if status is not None:
        stmt = stmt.where(Complaint.status == status.upper())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def is_complaint_assigned_to_cleaner(
    db: AsyncSession, complaint_id: int, cleaner_id: int
) -> bool:
    """Check if a cleaner has a task assigned for this complaint."""
    stmt = select(CleaningTask.id).where(
        CleaningTask.complaint_id == complaint_id,
        CleaningTask.assigned_to == cleaner_id,
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None



async def update_complaint_status(
    db: AsyncSession, complaint_id: int, new_status: ComplaintStatus
) -> Complaint | None:
    complaint = await get_complaint_by_id(db, complaint_id, load_citizen=False)
    if complaint is None:
        return None
    complaint.status = new_status
    await db.flush()
    await db.refresh(complaint)
    return complaint


async def get_complaint_counts_by_status(db: AsyncSession) -> dict[str, int]:
    """Returns {status_value: count} for dashboard stats."""
    result = await db.execute(
        select(Complaint.status, func.count(Complaint.id))
        .group_by(Complaint.status)
    )
    return {str(row[0].value): row[1] for row in result.all()}


async def get_average_cleanup_hours(db: AsyncSession) -> float | None:
    """Mean hours from report to finished cleanup, over resolved complaints."""
    result = await db.execute(
        select(Complaint.reported_at, CleaningTask.completed_at)
        .join(CleaningTask, CleaningTask.complaint_id == Complaint.id)
        .where(
            Complaint.status == ComplaintStatus.RESOLVED,
            CleaningTask.completed_at.is_not(None),
        )
    )
    hours = [(done - reported).total_seconds() / 3600 for reported, done in result.all()]
    return round(sum(hours) / len(hours), 1) if hours else None
