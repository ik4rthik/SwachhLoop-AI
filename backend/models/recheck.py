"""
SwachhLoop SI — ComplaintRecheck ORM Model
============================================
SQLAlchemy model for the complaint_rechecks table.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.session import Base


class ComplaintRecheck(Base):
    """
    A citizen's answer after visiting a place that staff approved as clean.

    It keeps the after-photo and approval time the citizen judged, because
    reopening the report removes them from the cleaning task.
    """
    __tablename__ = "complaint_rechecks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    complaint_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    still_there: Mapped[bool] = mapped_column(Boolean, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    extra_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)  # added from the device
    after_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
