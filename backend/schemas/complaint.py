"""
SwachhLoop SI — Complaint Schemas
===================================
Pydantic request/response models for the /api/complaints/* endpoints.
"""

from datetime import datetime
from pydantic import BaseModel, Field

from backend.schemas.photo import PhotoLink
from backend.services.authorities import AuthorityContact


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------

class ComplaintCreate(BaseModel):
    """POST /api/complaints — body (image is uploaded separately as multipart)"""
    title: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None)
    latitude: float | None = None
    longitude: float | None = None
    location_label: str | None = Field(default=None, max_length=300)
    waste_type: str | None = Field(default=None, max_length=100)
    priority: str = Field(default="MEDIUM")

    @classmethod
    def validate_priority(cls, v: str) -> str:
        allowed = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
        v = v.upper()
        if v not in allowed:
            raise ValueError(f"priority must be one of: {', '.join(sorted(allowed))}")
        return v


class ComplaintStatusUpdate(BaseModel):
    """PATCH /api/complaints/{id}/status"""
    status: str

    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"SUBMITTED", "VALIDATED", "ASSIGNED", "CLEANING", "VERIFICATION", "RESOLVED", "ESCALATED"}
        v = v.upper()
        if v not in allowed:
            raise ValueError(f"status must be one of: {', '.join(sorted(allowed))}")
        return v


class ComplaintAssign(BaseModel):
    """PATCH /api/complaints/{id}/assign"""
    cleaner_id: int


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------

class CitizenSummary(BaseModel):
    """Embedded citizen info in a complaint response."""
    id: int
    full_name: str
    email: str

    model_config = {"from_attributes": True}


class RecheckResponse(BaseModel):
    """What the citizen found after an approved cleanup."""
    still_there: bool
    note: str | None
    image_url: PhotoLink
    extra_image_url: PhotoLink
    after_image_url: PhotoLink  # the photo staff had approved
    approved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ComplaintResponse(BaseModel):
    """Full complaint detail response."""
    id: int
    citizen_id: int
    citizen: CitizenSummary | None = None
    title: str | None
    description: str | None
    image_url: PhotoLink  # taken with the live camera
    extra_image_url: PhotoLink = None  # added from the device
    latitude: float | None
    longitude: float | None
    location_label: str | None
    reported_at: datetime
    updated_at: datetime
    status: str
    priority: str
    waste_type: str | None
    waste_confidence: float | None
    assigned_cleaner: str | None = None
    task_id: int | None = None
    after_image_url: PhotoLink = None
    after_extra_image_url: PhotoLink = None
    completed_at: datetime | None = None
    # Deadline and recheck, decided by services/follow_up.py
    due_at: datetime | None = None
    is_overdue: bool = False
    escalated_at: datetime | None = None
    missed_deadlines: int = 0
    reopened_count: int = 0
    resolved_at: datetime | None = None
    citizen_confirmed_at: datetime | None = None
    can_recheck: bool = False
    recheck_until: datetime | None = None
    rechecks: list[RecheckResponse] = Field(default_factory=list)
    higher_authorities: list[AuthorityContact] = Field(default_factory=list)  # only while overdue
    # What staff can do next, decided by services/complaint_workflow.py
    next_statuses: list[str] = Field(default_factory=list)
    can_assign: bool = False

    model_config = {"from_attributes": True}


class MapMarker(BaseModel):
    """Map marker returned by GET /api/complaints/map-markers"""
    id: int
    lat: float | None
    lon: float | None
    type: str          # priority level used as visual type
    label: str | None
    complaint_id: int
