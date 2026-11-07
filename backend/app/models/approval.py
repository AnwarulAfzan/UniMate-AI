from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import GUID, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.assignment import Assignment
    from app.models.user import User
    from app.models.file import GeneratedFile
    from app.models.submission import Submission


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=generate_uuid, index=True)
    assignment_id: Mapped[str] = mapped_column(GUID(), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    generated_file_id: Mapped[str] = mapped_column(GUID(), ForeignKey("generated_files.id", ondelete="CASCADE"), nullable=False, index=True)
    file_sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    student_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    assignment: Mapped["Assignment"] = relationship("Assignment", back_populates="approvals")
    user: Mapped["User"] = relationship("User", back_populates="approvals")
    generated_file: Mapped["GeneratedFile"] = relationship("GeneratedFile", back_populates="approvals")
    submissions: Mapped[List["Submission"]] = relationship("Submission", back_populates="approval")
