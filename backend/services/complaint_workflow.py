"""
SwachhLoop AI — Complaint Workflow Rules
==========================================
The single definition of how a complaint moves from report to resolution.

    SUBMITTED -> VALIDATED -> ASSIGNED -> CLEANING -> VERIFICATION -> RESOLVED

  - ASSIGNED is reached only by assigning a cleaner.
  - CLEANING and VERIFICATION follow the cleaner's task.
  - RESOLVED needs a finished task with an after-photo, checked by staff.
  - Staff may escalate at any point, and send poor work back for re-cleaning.
"""

from backend.models.complaint import ComplaintStatus as C
from backend.models.task import CleaningTask, TaskStatus as T

_STAFF_TRANSITIONS: dict[C, tuple[C, ...]] = {
    C.SUBMITTED: (C.VALIDATED, C.ESCALATED),
    C.VALIDATED: (C.ESCALATED,),
    C.ASSIGNED: (C.ESCALATED,),
    C.CLEANING: (C.ESCALATED,),
    C.VERIFICATION: (C.RESOLVED, C.CLEANING, C.ESCALATED),
    C.ESCALATED: (C.RESOLVED, C.VALIDATED),
    C.RESOLVED: (C.ESCALATED,),
}

_ASSIGNABLE = {C.SUBMITTED, C.VALIDATED, C.ASSIGNED, C.CLEANING, C.ESCALATED}

_TASK_TRANSITIONS: dict[T, tuple[T, ...]] = {
    T.PENDING: (T.IN_PROGRESS,),
    T.IN_PROGRESS: (T.COMPLETED,),
}


def has_cleanup_evidence(task: CleaningTask | None) -> bool:
    return (
        task is not None
        and task.status == T.COMPLETED
        and bool(task.after_image_url)
    )


def next_statuses(current: C, task: CleaningTask | None) -> list[C]:
    """Statuses staff may choose now."""
    options = _STAFF_TRANSITIONS.get(current, ())
    if has_cleanup_evidence(task):
        return list(options)
    return [status for status in options if status != C.RESOLVED]


def can_assign(current: C) -> bool:
    return current in _ASSIGNABLE


def status_change_error(current: C, target: C, task: CleaningTask | None) -> str | None:
    """Why staff cannot make this change, or None when it is allowed."""
    if target in next_statuses(current, task):
        return None
    if target == C.RESOLVED and not has_cleanup_evidence(task):
        return "A complaint can be resolved only after the cleaner finishes the task with an after-photo."
    if target == C.ASSIGNED:
        return "Assign a cleaner to move this complaint to Assigned."
    return f"A complaint cannot go from {current.value} to {target.value}."


def task_change_error(task: CleaningTask, target: T) -> str | None:
    """Why the cleaner cannot make this change, or None when it is allowed."""
    if target not in _TASK_TRANSITIONS.get(task.status, ()):
        return f"A task cannot go from {task.status.value} to {target.value}."
    if target == T.COMPLETED and not task.after_image_url:
        return "Upload an after-photo before finishing this task."
    return None
