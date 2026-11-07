from datetime import datetime
from typing import Any, Dict, Optional, TYPE_CHECKING
from sqlalchemy import DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import GUID, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.assignment import Assignment
    from app.models.approval import Approval
    from app.models.file import GeneratedFile


class Submission(Base):
    __tablename__ = "submissions"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=generate_uuid, index=True)
    assignment_id: Mapped[str] = mapped_column(GUID(), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False, index=True)
    approval_id: Mapped[str] = mapped_column(GUID(), ForeignKey("approvals.id", ondelete="RESTRICT"), nullable=False, index=True)
    generated_file_id: Mapped[str] = mapped_column(GUID(), ForeignKey("generated_files.id", ondelete="RESTRICT"), nullable=False, index=True)
    lms_submission_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="PENDING", nullable=False)  # PENDING, UPLOADED, SUBMITTED, FAILED
    lms_response_payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    assignment: Mapped["Assignment"] = relationship("Assignment", back_populates="submissions")
    approval: Mapped["Approval"] = relationship("Approval", back_populates="submissions")
    generated_file: Mapped["GeneratedFile"] = relationship("GeneratedFile", back_populates="submissions")
