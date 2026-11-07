from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import GUID, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.file import GeneratedFile


class ReviewResult(Base):
    __tablename__ = "review_results"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=generate_uuid, index=True)
    generated_file_id: Mapped[str] = mapped_column(GUID(), ForeignKey("generated_files.id", ondelete="CASCADE"), nullable=False, index=True)
    iteration: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quality_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)  # 0.00 to 100.00
    rubric_evaluation: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    code_test_results: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    math_validation_results: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    detected_flaws: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    reviewer_agent_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    generated_file: Mapped["GeneratedFile"] = relationship("GeneratedFile", back_populates="reviews")
