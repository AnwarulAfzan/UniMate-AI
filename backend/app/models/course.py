from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import UUIDMixin, TimestampMixin, GUID

if TYPE_CHECKING:
    from app.models.lms import LMSConnection
    from app.models.assignment import Assignment


class Course(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("lms_connection_id", "external_course_id", name="uq_lms_course"),
    )

    lms_connection_id: Mapped[str] = mapped_column(GUID(), ForeignKey("lms_connections.id", ondelete="CASCADE"), nullable=False, index=True)
    external_course_id: Mapped[str] = mapped_column(String(100), nullable=False)
    course_name: Mapped[str] = mapped_column(String(255), nullable=False)
    course_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_monitored: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    lms_connection: Mapped["LMSConnection"] = relationship("LMSConnection", back_populates="courses")
    assignments: Mapped[List["Assignment"]] = relationship("Assignment", back_populates="course", cascade="all, delete-orphan")
