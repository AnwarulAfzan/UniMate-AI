from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import UUIDMixin, TimestampMixin, GUID

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.course import Course


class LMSConnection(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "lms_connections"
    __table_args__ = (
        UniqueConstraint("user_id", "lms_type", "base_url", name="uq_user_lms"),
    )

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lms_type: Mapped[str] = mapped_column(String(50), default="moodle", nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    encrypted_token: Mapped[str] = mapped_column(Text, nullable=False)
    sync_interval_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="lms_connections")
    courses: Mapped[List["Course"]] = relationship("Course", back_populates="lms_connection", cascade="all, delete-orphan")
