from datetime import datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import BigInteger, DateTime, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import UUIDMixin, TimestampMixin, GUID, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.course import Course
    from app.models.job import ProcessingJob
    from app.models.file import GeneratedFile
    from app.models.approval import Approval
    from app.models.submission import Submission


class Assignment(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint("course_id", "external_assignment_id", name="uq_course_assignment"),
    )

    course_id: Mapped[str] = mapped_column(GUID(), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    external_assignment_id: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # State Machine: DETECTED, DOWNLOADING, DOWNLOADED, ANALYZING, GENERATING,
    # TESTING, REVIEWING, CORRECTING, READY_FOR_APPROVAL, APPROVED, SUBMITTING,
    # SUBMITTED, FAILED, NEEDS_STUDENT_INPUT, REJECTED
    status: Mapped[str] = mapped_column(String(50), default="DETECTED", nullable=False, index=True)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # programming, math_eng, report, etc.
    
    # Task Specification extracted by Assignment Analysis Agent
    task_specification: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    needs_clarification_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    student_clarification_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    course: Mapped["Course"] = relationship("Course", back_populates="assignments")
    files: Mapped[List["AssignmentFile"]] = relationship("AssignmentFile", back_populates="assignment", cascade="all, delete-orphan")
    jobs: Mapped[List["ProcessingJob"]] = relationship("ProcessingJob", back_populates="assignment", cascade="all, delete-orphan")
    generated_files: Mapped[List["GeneratedFile"]] = relationship("GeneratedFile", back_populates="assignment", cascade="all, delete-orphan")
    approvals: Mapped[List["Approval"]] = relationship("Approval", back_populates="assignment", cascade="all, delete-orphan")
    submissions: Mapped[List["Submission"]] = relationship("Submission", back_populates="assignment", cascade="all, delete-orphan")


class AssignmentFile(Base):
    __tablename__ = "assignment_files"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=generate_uuid, index=True)
    assignment_id: Mapped[str] = mapped_column(GUID(), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    assignment: Mapped["Assignment"] = relationship("Assignment", back_populates="files")
