"""
SwachhLoop SI — Complaints Routes
====================================
Endpoints:
    POST   /api/complaints                — submit new complaint (citizen)
    GET    /api/complaints                — list complaints (role-filtered)
    GET    /api/complaints/map-markers    — map data
    GET    /api/complaints/{id}           — get single complaint
    PATCH  /api/complaints/{id}/status    — update status (staff/admin)
    PATCH  /api/complaints/{id}/assign    — assign task (staff/admin)
    POST   /api/complaints/{id}/recheck   — is an approved cleanup really clean? (reporter)
"""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user, require_staff_or_admin
from backend.core.config import settings
from backend.db.session import get_db
from backend.models.complaint import ComplaintPriority, ComplaintStatus
from backend.models.recheck import ComplaintRecheck
from backend.models.user import User, UserRole
from backend.repositories import complaint_repo, task_repo, notification_repo
from backend.schemas.complaint import (
    ComplaintAssign, ComplaintResponse, ComplaintStatusUpdate, MapMarker, RecheckResponse,
)
from backend.services.audit_service import (
    ACTION_ASSIGN_TASK, ACTION_RECHECK_COMPLAINT, ACTION_SUBMIT_COMPLAINT, ACTION_UPDATE_COMPLAINT_STATUS, log_event
)
from backend.services import complaint_workflow as workflow, follow_up
from backend.services.authorities import HIGHER_AUTHORITIES
from backend.services.complaint_analyzer import UrgencyLevel, get_complaint_analyzer
from backend.services.image_service import store_photos, was_sent
from backend.services.waste_detector import get_waste_detector
from backend.models.notification import NotificationType

logger = logging.getLogger(__name__)
router = APIRouter()


def _complaint_to_response(c) -> ComplaintResponse:
    assigned_cleaner = None
    task_id = None
    if hasattr(c, "task") and c.task:
        task_id = c.task.id
        if hasattr(c.task, "assigned_cleaner") and c.task.assigned_cleaner:
            assigned_cleaner = c.task.assigned_cleaner.full_name

    citizen_summary = None
    if hasattr(c, "citizen") and c.citizen:
        from backend.schemas.complaint import CitizenSummary
        citizen_summary = CitizenSummary.model_validate(c.citizen)

    return ComplaintResponse(
        id=c.id,
        citizen_id=c.citizen_id,
        citizen=citizen_summary,
        title=c.title,
        description=c.description,
        image_url=c.image_url,
        extra_image_url=c.extra_image_url,
        latitude=c.latitude,
        longitude=c.longitude,
        location_label=c.location_label,
        reported_at=c.reported_at,
        updated_at=c.updated_at,
        status=c.status.value if hasattr(c.status, "value") else str(c.status),
        priority=c.priority.value if hasattr(c.priority, "value") else str(c.priority),
        waste_type=c.waste_type,
        waste_confidence=c.waste_confidence,
        assigned_cleaner=assigned_cleaner,
        task_id=task_id,
        after_image_url=c.task.after_image_url if c.task else None,
        after_extra_image_url=c.task.after_extra_image_url if c.task else None,
        completed_at=c.task.completed_at if c.task else None,
        due_at=c.due_at,
        is_overdue=follow_up.is_overdue(c),
        escalated_at=c.escalated_at,
        missed_deadlines=c.missed_deadlines,
        reopened_count=c.reopened_count,
        resolved_at=c.resolved_at,
        citizen_confirmed_at=c.citizen_confirmed_at,
        can_recheck=follow_up.recheck_error(c) is None,
        recheck_until=follow_up.recheck_until(c),
        rechecks=[RecheckResponse.model_validate(r) for r in c.rechecks],
        higher_authorities=HIGHER_AUTHORITIES if follow_up.is_overdue(c) else [],
        next_statuses=[s.value for s in workflow.next_statuses(c.status, c.task)],
        can_assign=workflow.can_assign(c.status),
    )


async def _assess_report(
    description: str | None, photo: bytes | None
) -> tuple[str | None, float | None, ComplaintPriority]:
    """
    Suggest (waste type, confidence, priority) for a new report.

    A confidence is returned only when a trained model looked at the photo. The
    built-in detector guesses from the image shape, so it is not used here.
    """
    waste_type: str | None = None
    confidence: float | None = None
    priority = ComplaintPriority.MEDIUM

    try:
        detector = get_waste_detector()
        if photo and detector.uses_trained_model:
            detection = await detector.detect(photo)
            if detection.detected and detection.waste_types:
                waste_type, confidence = detection.waste_types[0], detection.confidence

        if description:
            analysis = await get_complaint_analyzer().analyze(description)
            if waste_type is None and analysis.waste_types and analysis.waste_types[0] != "general waste":
                waste_type = analysis.waste_types[0]
            if analysis.urgency in (UrgencyLevel.HIGH, UrgencyLevel.CRITICAL):
                priority = ComplaintPriority(analysis.urgency.value.upper())
    except Exception as err:  # A failed suggestion must never lose the report.
        logger.warning("Automatic assessment of a report failed: %s", err)

    return waste_type, confidence, priority


# ---------------------------------------------------------------------------
# POST /api/complaints
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new waste complaint",
)
async def submit_complaint(
    request: Request,
    title: str | None = Form(default=None, max_length=255),
    description: str | None = Form(default=None, max_length=settings.max_complaint_text_length),
    latitude: float | None = Form(default=None, ge=-90, le=90),
    longitude: float | None = Form(default=None, ge=-180, le=180),
    location_label: str | None = Form(default=None, max_length=300),
    waste_type: str | None = Form(default=None, max_length=100),
    priority: str | None = Form(default=None),
    image: UploadFile | None = File(default=None, description="Photo taken with the live camera (required)"),
    extra_image: UploadFile | None = File(default=None, description="Photo added from the device (optional)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ComplaintResponse:
    """
    Submit a waste report. It must show the waste, say what is wrong and where.

    `image` is the photo the app took with the camera. The server cannot prove
    that a photo is live; the app offers no other way to fill this field.

    Anything the reporter leaves out (waste type, priority) is suggested from
    the description; what they do provide is never overwritten.
    """
    title = (title or "").strip() or None
    description = (description or "").strip() or None
    location_label = (location_label or "").strip() or None
    waste_type = (waste_type or "").strip() or None

    def reject(detail: str) -> HTTPException:
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)

    if title is None and description is None:
        raise reject("Describe the problem.")
    if (latitude is None) != (longitude is None):
        raise reject("Provide both latitude and longitude, or neither.")
    if location_label is None and latitude is None:
        raise reject("Provide an address or GPS coordinates so a cleaner can find the place.")
    if not was_sent(image):
        raise reject("Take a photo of the waste with the camera.")

    priority_enum: ComplaintPriority | None = None
    if priority:
        try:
            priority_enum = ComplaintPriority(priority.upper())
        except ValueError:
            raise reject(f"Invalid priority: {priority!r}. Use LOW, MEDIUM, HIGH, or CRITICAL.")

    image_url, extra_image_url, photo = await store_photos(image, extra_image)

    suggested_type, confidence, suggested_priority = await _assess_report(description, photo)
    if waste_type is not None:
        confidence = None  # The reporter chose the type, so no model confidence applies.

    if title is None:
        first_line = description.splitlines()[0]
        title = first_line if len(first_line) <= 80 else first_line[:79].rstrip() + "…"

    complaint = await complaint_repo.create_complaint(
        db=db,
        citizen_id=current_user.id,
        title=title,
        description=description,
        latitude=latitude,
        longitude=longitude,
        location_label=location_label,
        waste_type=waste_type or suggested_type,
        priority=priority_enum or suggested_priority,
        image_url=image_url,
        extra_image_url=extra_image_url,
        waste_confidence=confidence,
        due_at=follow_up.new_deadline(waste_type or suggested_type),
    )

    await log_event(
        db,
        action=ACTION_SUBMIT_COMPLAINT,
        actor_id=current_user.id,
        resource_type="complaint",
        resource_id=str(complaint.id),
        detail=f"Complaint submitted: {title or 'Untitled'}",
        ip_address=request.client.host if request.client else None,
    )

    # Reload with citizen relationship
    complaint = await complaint_repo.get_complaint_by_id(db, complaint.id)
    logger.info(f"Complaint {complaint.id} submitted by user {current_user.id}")
    return _complaint_to_response(complaint)


# ---------------------------------------------------------------------------
# GET /api/complaints/map-markers  (must be before /{id} to avoid routing conflict)
# ---------------------------------------------------------------------------

@router.get(
    "/map-markers",
    response_model=list[MapMarker],
    summary="Get complaint locations for map display",
)
async def get_map_markers(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MapMarker]:
    """All complaints with lat/lon for map display. Available to all authenticated users."""
    complaints = await complaint_repo.get_complaints(db, limit=500)
    markers = []
    for c in complaints:
        if c.latitude is None or c.longitude is None:
            continue
        markers.append(MapMarker(
            id=c.id,
            lat=c.latitude,
            lon=c.longitude,
            type=c.priority.value if c.priority else "MEDIUM",
            label=c.title or c.location_label,
            complaint_id=c.id,
        ))
    return markers


# ---------------------------------------------------------------------------
# GET /api/complaints
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=list[ComplaintResponse],
    summary="List complaints (role-filtered)",
)
async def list_complaints(
    status: str | None = None,
    priority: str | None = None,
    needs_attention: bool = False,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ComplaintResponse]:
    """
    Role-based filtering:
    - Citizen: sees only their own complaints.
    - Cleaner: sees only complaints assigned to them.
    - Staff / Admin: sees all complaints, or with needs_attention=true only the
      open ones that are overdue, reopened, escalated or critical.
    """
    if current_user.role == UserRole.CITIZEN:
        complaints = await complaint_repo.get_complaints(
            db,
            citizen_id=current_user.id,
            status=status,
            priority=priority,
            limit=limit,
            offset=offset,
        )
    elif current_user.role == UserRole.CLEANER:
        complaints = await complaint_repo.get_complaints_for_cleaner(
            db,
            cleaner_id=current_user.id,
            status=status,
            limit=limit,
            offset=offset,
        )
    elif needs_attention:
        complaints = await complaint_repo.get_complaints_needing_attention(db, limit=limit, offset=offset)
    else:
        complaints = await complaint_repo.get_complaints(
            db,
            citizen_id=None,
            status=status,
            priority=priority,
            limit=limit,
            offset=offset,
        )
    return [_complaint_to_response(c) for c in complaints]


# ---------------------------------------------------------------------------
# GET /api/complaints/{id}
# ---------------------------------------------------------------------------

@router.get(
    "/{complaint_id}",
    response_model=ComplaintResponse,
    summary="Get a single complaint",
)
async def get_complaint(
    complaint_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ComplaintResponse:
    complaint = await complaint_repo.get_complaint_by_id(db, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")

    # Citizens can only view their own complaints
    if current_user.role == UserRole.CITIZEN and complaint.citizen_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    # Cleaners can only view complaints assigned to them
    if current_user.role == UserRole.CLEANER:
        is_assigned = await complaint_repo.is_complaint_assigned_to_cleaner(db, complaint_id, current_user.id)
        if not is_assigned:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    return _complaint_to_response(complaint)


# ---------------------------------------------------------------------------
# PATCH /api/complaints/{id}/status
# ---------------------------------------------------------------------------

@router.patch(
    "/{complaint_id}/status",
    response_model=ComplaintResponse,
    summary="Update complaint status (staff/admin only)",
)
async def update_status(
    complaint_id: int,
    request: Request,
    new_status: str | None = None,
    body: ComplaintStatusUpdate | None = None,
    current_user: User = Depends(require_staff_or_admin),
    db: AsyncSession = Depends(get_db),
) -> ComplaintResponse:
    target_status = None
    if body is not None and body.status:
        target_status = body.status
    elif new_status is not None:
        target_status = new_status

    if not target_status:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Status value is required.",
        )

    try:
        status_enum = ComplaintStatus(target_status.upper())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid status: {target_status!r}",
        )

    complaint = await complaint_repo.get_complaint_by_id(db, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")

    task = complaint.task
    error = workflow.status_change_error(complaint.status, status_enum, task)
    if error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=error)

    # Sent back for re-cleaning: the cleaner must work again and take a new photo.
    if status_enum == ComplaintStatus.CLEANING and task is not None:
        await task_repo.reopen_task(db, task)
        if task.assigned_to is not None:
            await notification_repo.create_notification(
                db=db,
                user_id=task.assigned_to,
                title="Cleanup Needs More Work",
                message=f"Complaint #{complaint_id} was sent back. Clean the site again and upload a new after-photo.",
                type=NotificationType.WARNING,
            )

    if status_enum == ComplaintStatus.RESOLVED:
        follow_up.mark_resolved(complaint)
    elif complaint.status == ComplaintStatus.RESOLVED:
        follow_up.restart_deadline(complaint)
    await complaint_repo.update_complaint_status(db, complaint_id, status_enum)

    if status_enum == ComplaintStatus.RESOLVED:
        await notification_repo.create_notification(
            db=db,
            user_id=complaint.citizen_id,
            title="Complaint Resolved",
            message=(
                f"Your complaint #{complaint_id} has been cleaned and checked by municipal staff. "
                f"You don't need to do anything. If the waste is still there, you can reopen the report within "
                f"{settings.recheck_window_days:g} days."
            ),
            type=NotificationType.SUCCESS,
        )

    await log_event(
        db,
        action=ACTION_UPDATE_COMPLAINT_STATUS,
        actor_id=current_user.id,
        resource_type="complaint",
        resource_id=str(complaint_id),
        detail=f"Status changed to {target_status.upper()}",
        ip_address=request.client.host if request.client else None,
    )

    complaint = await complaint_repo.get_complaint_by_id(db, complaint_id)
    return _complaint_to_response(complaint)


# ---------------------------------------------------------------------------
# POST /api/complaints/{id}/recheck
# ---------------------------------------------------------------------------

@router.post(
    "/{complaint_id}/recheck",
    response_model=ComplaintResponse,
    summary="The reporter says whether an approved cleanup is really clean",
)
async def recheck_complaint(
    complaint_id: int,
    request: Request,
    still_there: bool = Form(...),
    note: str | None = Form(default=None, max_length=1000),
    image: UploadFile | None = File(default=None, description="Photo taken with the live camera"),
    extra_image: UploadFile | None = File(default=None, description="Photo added from the device (optional)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ComplaintResponse:
    """
    Confirming closes the report. "Still there" needs a new camera photo; it reopens the
    report with a new deadline and tells the cleaner, staff and senior officers.
    """
    complaint = await complaint_repo.get_complaint_by_id(db, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    if complaint.citizen_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Only the person who reported this can recheck it."
        )
    error = follow_up.recheck_error(complaint)
    if error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=error)

    if still_there and not was_sent(image):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Take a new photo with the camera that shows the waste is still there.",
        )
    image_url, extra_image_url, _ = await store_photos(image, extra_image) if was_sent(image) else (None, None, None)

    task = complaint.task
    db.add(ComplaintRecheck(
        complaint_id=complaint_id,
        still_there=still_there,
        note=(note or "").strip() or None,
        image_url=image_url,
        extra_image_url=extra_image_url,
        after_image_url=task.after_image_url if task else None,
        approved_at=complaint.resolved_at,
    ))

    if still_there:
        follow_up.restart_deadline(complaint)
        complaint.reopened_count += 1
        cleaner = task.assigned_cleaner if task else None
        if task is not None:
            await task_repo.reopen_task(db, task)
        if cleaner is not None and cleaner.is_active:
            complaint.status = ComplaintStatus.CLEANING
            await notification_repo.create_notification(
                db=db,
                user_id=cleaner.id,
                title="Cleanup Needs More Work",
                message=f"The citizen says the waste in complaint #{complaint_id} is still there. "
                        "Clean the site again and upload a new after-photo.",
                type=NotificationType.WARNING,
            )
        else:
            complaint.status = ComplaintStatus.VALIDATED  # staff choose another cleaner
        await follow_up.notify_officers(
            db,
            title="Citizen Says Waste Is Still There",
            message=f"Complaint #{complaint_id} was approved as clean but has been reopened with a new photo.",
        )
    else:
        complaint.citizen_confirmed_at = datetime.now(timezone.utc)

    await db.flush()
    await log_event(
        db,
        action=ACTION_RECHECK_COMPLAINT,
        actor_id=current_user.id,
        resource_type="complaint",
        resource_id=str(complaint_id),
        detail="Citizen reopened the report: waste still there" if still_there else "Citizen confirmed the cleanup",
        ip_address=request.client.host if request.client else None,
    )
    db.expire(complaint)
    complaint = await complaint_repo.get_complaint_by_id(db, complaint_id)
    return _complaint_to_response(complaint)


# ---------------------------------------------------------------------------
# PATCH /api/complaints/{id}/assign
# ---------------------------------------------------------------------------

@router.patch(
    "/{complaint_id}/assign",
    response_model=ComplaintResponse,
    summary="Assign complaint to a cleaner and create a task (staff/admin only)",
)
async def assign_complaint(
    complaint_id: int,
    request: Request,
    cleaner_id: int | None = None,
    body: ComplaintAssign | None = None,
    current_user: User = Depends(require_staff_or_admin),
    db: AsyncSession = Depends(get_db),
) -> ComplaintResponse:
    target_cleaner_id = None
    if body is not None and body.cleaner_id is not None:
        target_cleaner_id = body.cleaner_id
    elif cleaner_id is not None:
        target_cleaner_id = cleaner_id

    if target_cleaner_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="cleaner_id is required.",
        )

    complaint = await complaint_repo.get_complaint_by_id(db, complaint_id, load_citizen=False)
    if complaint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    if not workflow.can_assign(complaint.status):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A complaint in {complaint.status.value} cannot be assigned.",
        )

    # Check cleaner exists
    from backend.repositories.user_repo import get_user_by_id
    cleaner = await get_user_by_id(db, target_cleaner_id)
    if cleaner is None or cleaner.role != UserRole.CLEANER:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cleaner not found.")
    if not cleaner.is_active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This cleaner's account is inactive.")

    # Create or update task
    existing_task = await task_repo.get_task_by_complaint_id(db, complaint_id)
    if existing_task is None:
        await task_repo.create_task(
            db=db,
            complaint_id=complaint_id,
            assigned_to=target_cleaner_id,
            assigned_by=current_user.id,
            before_image_url=complaint.image_url,
        )
    else:
        await task_repo.reassign_task(db, existing_task, target_cleaner_id, current_user.id)

    # Update complaint status to ASSIGNED
    await complaint_repo.update_complaint_status(db, complaint_id, ComplaintStatus.ASSIGNED)

    # Notify the cleaner
    await notification_repo.create_notification(
        db=db,
        user_id=target_cleaner_id,
        title="New Task Assigned",
        message=f"You have been assigned a new cleaning task for complaint #{complaint_id}.",
        type=NotificationType.INFO,
    )

    # Notify the citizen
    await notification_repo.create_notification(
        db=db,
        user_id=complaint.citizen_id,
        title="Complaint Assigned",
        message=f"Your complaint #{complaint_id} has been assigned to cleaner {cleaner.full_name}.",
        type=NotificationType.INFO,
    )

    await log_event(
        db,
        action=ACTION_ASSIGN_TASK,
        actor_id=current_user.id,
        resource_type="complaint",
        resource_id=str(complaint_id),
        detail=f"Assigned to cleaner {target_cleaner_id} ({cleaner.full_name})",
        ip_address=request.client.host if request.client else None,
    )

    complaint = await complaint_repo.get_complaint_by_id(db, complaint_id)
    return _complaint_to_response(complaint)

