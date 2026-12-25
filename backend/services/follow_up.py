"""
SwachhLoop SI — Deadlines, Escalation and Citizen Recheck
===========================================================
What happens when waste is not cleaned in time, or not cleaned at all.

  - Every report gets a deadline. It counts until staff approve the cleanup.
  - A missed deadline is escalated once: staff, senior officers and the citizen
    are told. The report keeps its status, so work on it can continue.
  - After approval the citizen may recheck the place, but never has to: without
    an answer the report stays resolved. "Still there" reopens it with a new
    deadline; every answer is kept as evidence.

Administrators act as the senior officers until local bodies are modelled.
Notifications are only shown inside the app, so it does not matter that free
hosting sleeps: missed deadlines are escalated as soon as it wakes up.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.models.complaint import Complaint, ComplaintStatus
from backend.models.notification import NotificationType
from backend.models.user import User, UserRole
from backend.repositories import notification_repo
from backend.services.audit_service import ACTION_ESCALATE_OVERDUE, log_event
from backend.services.authorities import HIGHER_AUTHORITIES

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(moment: datetime) -> datetime:
    """SQLite returns UTC times without saying so."""
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

def new_deadline(waste_type: str | None, start: datetime | None = None) -> datetime:
    dead_animal = "dead animal" in (waste_type or "").lower()
    hours = settings.dead_animal_deadline_hours if dead_animal else settings.cleanup_deadline_hours
    return (start or _now()) + timedelta(hours=hours)


def is_overdue(complaint: Complaint) -> bool:
    return (
        complaint.status != ComplaintStatus.RESOLVED
        and complaint.due_at is not None
        and _utc(complaint.due_at) <= _now()
    )


def recheck_until(complaint: Complaint) -> datetime | None:
    """Until when the citizen can dispute an approved cleanup."""
    if complaint.status != ComplaintStatus.RESOLVED or complaint.resolved_at is None:
        return None
    return _utc(complaint.resolved_at) + timedelta(days=settings.recheck_window_days)


def recheck_error(complaint: Complaint) -> str | None:
    """Why the citizen cannot recheck now, or None when they can."""
    until = recheck_until(complaint)
    if until is None:
        return "You can check the cleanup after municipal staff have approved it."
    if complaint.citizen_confirmed_at is not None:
        return "You have already confirmed that this place is clean."
    if until <= _now():
        return "The time to recheck this report has passed. Please send a new report."
    return None


def mark_resolved(complaint: Complaint) -> None:
    complaint.resolved_at = _now()
    complaint.citizen_confirmed_at = None


def restart_deadline(complaint: Complaint) -> None:
    """A resolved report is open again."""
    complaint.resolved_at = None
    complaint.citizen_confirmed_at = None
    complaint.escalated_at = None
    complaint.due_at = new_deadline(complaint.waste_type)


# ---------------------------------------------------------------------------
# Escalation
# ---------------------------------------------------------------------------

async def notify_officers(db: AsyncSession, title: str, message: str) -> None:
    """Tell all active staff and senior officers."""
    officers = await db.scalars(
        select(User.id).where(
            User.role.in_([UserRole.MUNICIPAL_STAFF, UserRole.ADMIN]), User.is_active.is_(True)
        )
    )
    for user_id in officers.all():
        await notification_repo.create_notification(
            db=db, user_id=user_id, title=title, message=message, type=NotificationType.WARNING
        )


async def escalate_overdue(db: AsyncSession) -> int:
    """
    Escalate every report whose deadline has passed. Returns how many.

    One UPDATE both finds and claims them, so two servers running at the same
    time (as during a deployment) never escalate the same report twice.
    """
    now = _now()
    claimed = await db.execute(
        update(Complaint)
        .where(
            Complaint.status != ComplaintStatus.RESOLVED,
            Complaint.due_at <= now,
            Complaint.escalated_at.is_(None),
        )
        .values(escalated_at=now, missed_deadlines=Complaint.missed_deadlines + 1)
        .returning(Complaint.id, Complaint.citizen_id, Complaint.missed_deadlines)
        .execution_options(synchronize_session=False)
    )
    overdue = claimed.all()
    contact = HIGHER_AUTHORITIES[0]
    for complaint_id, citizen_id, missed in overdue:
        await notify_officers(
            db,
            title="Report Overdue",
            message=f"Complaint #{complaint_id} was not resolved by its deadline. Please act on it now.",
        )
        await notification_repo.create_notification(
            db=db,
            user_id=citizen_id,
            title="Your Report Is Overdue",
            message=(
                f"Complaint #{complaint_id} was not resolved in time. Senior officers have been told. "
                f"You can also contact the {contact.name} about the delay: {contact.channel} {contact.number}. "
                "Open the report for more contacts."
            ),
            type=NotificationType.WARNING,
        )
        await log_event(
            db,
            action=ACTION_ESCALATE_OVERDUE,
            resource_type="complaint",
            resource_id=str(complaint_id),
            detail=f"Complaint #{complaint_id} missed its deadline (missed so far: {missed})",
        )
    return len(overdue)


async def watch_deadlines() -> None:
    """Runs for as long as the server does, starting with an immediate check."""
    from backend.db.session import AsyncSessionLocal

    while True:
        try:
            async with AsyncSessionLocal() as db:
                count = await escalate_overdue(db)
                await db.commit()
            if count:
                logger.info("Escalated %s overdue complaint(s).", count)
        except Exception:  # One failed check must not end the later ones.
            logger.exception("Checking the deadlines failed; trying again later.")
        await asyncio.sleep(settings.escalation_check_minutes * 60)
