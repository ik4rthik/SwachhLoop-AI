"""
SwachhLoop SI — Tasks Routes
================================
Endpoints:
    GET    /api/tasks         — list tasks (role-filtered)
    GET    /api/tasks/{id}    — get single task
    PATCH  /api/tasks/{id}    — update status (cleaner: own tasks only)
    POST   /api/tasks/{id}/evidence — upload after-image (cleaner)
"""

import logging

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user, require_staff_or_admin
from backend.db.session import get_db
from backend.models.task import TaskStatus
from backend.models.user import User, UserRole
from backend.repositories import task_repo, user_repo
from backend.schemas.auth import UserResponse
from backend.schemas.task import TaskResponse, TaskStatusUpdate
from backend.services.audit_service import ACTION_UPDATE_TASK_STATUS, ACTION_UPLOAD_EVIDENCE, log_event
from backend.services import complaint_workflow as workflow
from backend.services.image_service import store_photos

logger = logging.getLogger(__name__)
router = APIRouter()


def _task_to_response(task) -> TaskResponse:
    """Build TaskResponse with embedded complaint fields."""
    c = task.complaint if hasattr(task, "complaint") and task.complaint else None
    return TaskResponse(
        id=task.id,
        complaint_id=task.complaint_id,
        assigned_to=task.assigned_to,
        assigned_by=task.assigned_by,
        status=task.status.value if hasattr(task.status, "value") else task.status,
        estimated_time=task.estimated_time,
        distance=task.distance,
        notes=task.notes,
        before_image_url=task.before_image_url or (c.image_url if c else None),
        before_extra_image_url=c.extra_image_url if c else None,
        after_image_url=task.after_image_url,
        after_extra_image_url=task.after_extra_image_url,
        assigned_at=task.assigned_at,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
        complaint_title=c.title if c else None,
        complaint_description=c.description if c else None,
        complaint_location=c.location_label if c else None,
        complaint_latitude=c.latitude if c else None,
        complaint_longitude=c.longitude if c else None,
        complaint_priority=c.priority.value if c and c.priority else None,
        complaint_waste_type=c.waste_type if c else None,
        complaint_due_at=c.due_at if c else None,
    )


# ---------------------------------------------------------------------------
# GET /api/tasks/cleaners  (must be before /{task_id} to avoid route conflict)
# ---------------------------------------------------------------------------

@router.get(
    "/cleaners",
    response_model=list[UserResponse],
    summary="List active cleaners for assignment (staff/admin only)",
)
async def list_cleaners(
    current_user: User = Depends(require_staff_or_admin),
    db: AsyncSession = Depends(get_db),
) -> list[UserResponse]:
    """Retrieve all active cleaner accounts for task assignment."""
    cleaners = await user_repo.get_users_by_role(db, UserRole.CLEANER)
    return [UserResponse.model_validate(c) for c in cleaners if c.is_active]


# ---------------------------------------------------------------------------
# GET /api/tasks
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=list[TaskResponse],
    summary="List cleaning tasks (role-filtered)",
)
async def list_tasks(
    task_status: str | None = None,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[TaskResponse]:
    """
    - Citizen: access forbidden (403).
    - Cleaner: sees only tasks assigned to them.
    - Staff / Admin: sees all tasks.
    """
    if current_user.role == UserRole.CITIZEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to cleaners, municipal staff, and administrators.",
        )

    cleaner_id = None
    if current_user.role == UserRole.CLEANER:
        cleaner_id = current_user.id

    tasks = await task_repo.get_tasks(
        db, cleaner_id=cleaner_id, status=task_status, limit=limit, offset=offset
    )
    return [_task_to_response(t) for t in tasks]


# ---------------------------------------------------------------------------
# GET /api/tasks/{id}
# ---------------------------------------------------------------------------

@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get a single cleaning task",
)
async def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    if current_user.role == UserRole.CITIZEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to cleaners, municipal staff, and administrators.",
        )

    task = await task_repo.get_task_by_id(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")

    # Cleaners can only see their own tasks
    if current_user.role == UserRole.CLEANER and task.assigned_to != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    return _task_to_response(task)


# ---------------------------------------------------------------------------
# PATCH /api/tasks/{id}
# ---------------------------------------------------------------------------

@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update task status",
)
async def update_task(
    task_id: int,
    body: TaskStatusUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    """
    Cleaners can update their own tasks.
    Staff/Admin can update any task.
    Citizens cannot access tasks.
    """
    if current_user.role == UserRole.CITIZEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to cleaners, municipal staff, and administrators.",
        )

    task = await task_repo.get_task_by_id(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")

    # Cleaners can only update their own tasks
    if current_user.role == UserRole.CLEANER and task.assigned_to != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    try:
        new_status = TaskStatus(body.status.upper())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid status: {body.status!r}. Use IN_PROGRESS or COMPLETED.",
        )

    error = workflow.task_change_error(task, new_status)
    if error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=error)

    task = await task_repo.update_task_status(db, task_id, new_status, actor_id=current_user.id)

    # Sync linked complaint status with task lifecycle
    from backend.repositories.complaint_repo import update_complaint_status
    from backend.models.complaint import ComplaintStatus

    if new_status == TaskStatus.IN_PROGRESS:
        await update_complaint_status(db, task.complaint_id, ComplaintStatus.CLEANING)
    elif new_status == TaskStatus.COMPLETED:
        await update_complaint_status(db, task.complaint_id, ComplaintStatus.VERIFICATION)

    await log_event(
        db,
        action=ACTION_UPDATE_TASK_STATUS,
        actor_id=current_user.id,
        resource_type="task",
        resource_id=str(task_id),
        detail=f"Task status changed to {new_status.value}",
        ip_address=request.client.host if request.client else None,
    )

    task = await task_repo.get_task_by_id(db, task_id)
    return _task_to_response(task)


# ---------------------------------------------------------------------------
# POST /api/tasks/{id}/evidence
# ---------------------------------------------------------------------------

@router.post(
    "/{task_id}/evidence",
    response_model=TaskResponse,
    summary="Upload cleanup evidence (after-image)",
)
async def upload_evidence(
    task_id: int,
    request: Request,
    image: UploadFile = File(..., description="Photo taken with the live camera"),
    extra_image: UploadFile | None = File(default=None, description="Photo added from the device (optional)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskResponse:
    """Upload the after-cleanup photo. Required before a task can be completed."""
    if current_user.role == UserRole.CITIZEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to cleaners, municipal staff, and administrators.",
        )

    task = await task_repo.get_task_by_id(db, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")

    if current_user.role == UserRole.CLEANER and task.assigned_to != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    if task.status != TaskStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="After-photos can be added only while the task is in progress.",
        )

    url, extra_url, _ = await store_photos(image, extra_image)
    task = await task_repo.update_task_after_image(db, task_id, url, extra_url)

    await log_event(
        db,
        action=ACTION_UPLOAD_EVIDENCE,
        actor_id=current_user.id,
        resource_type="task",
        resource_id=str(task_id),
        detail=f"After-image uploaded: {url}",
        ip_address=request.client.host if request.client else None,
    )

    task = await task_repo.get_task_by_id(db, task_id)
    return _task_to_response(task)

