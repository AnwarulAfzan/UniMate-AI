from datetime import datetime
from decimal import Decimal
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import UUIDMixin, TimestampMixin, GUID, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.job import ProcessingJob


class AIProviderConfiguration(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "ai_provider_configurations"

    provider_name: Mapped[str] = mapped_column(String(50), nullable=False)  # openai, anthropic, gemini, ollama
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    encrypted_api_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    api_base_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    max_tokens: Mapped[int] = mapped_column(Integer, default=4096, nullable=False)
    temperature: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0.20"), nullable=False)
    cost_per_1k_input_tokens: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=Decimal("0.00"), nullable=False)
    cost_per_1k_output_tokens: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=Decimal("0.00"), nullable=False)

    # Relationships
    ai_runs: Mapped[List["AIRun"]] = relationship("AIRun", back_populates="provider_config")


class AIRun(Base):
    __tablename__ = "ai_runs"

    id: Mapped[str] = mapped_column(GUID(), primary_key=True, default=generate_uuid, index=True)
    job_id: Mapped[Optional[str]] = mapped_column(GUID(), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    provider_config_id: Mapped[Optional[str]] = mapped_column(GUID(), ForeignKey("ai_provider_configurations.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_name: Mapped[str] = mapped_column(String(50), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(10, 6), default=Decimal("0.00"), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="SUCCESS", nullable=False)  # SUCCESS, FAILED
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    job: Mapped[Optional["ProcessingJob"]] = relationship("ProcessingJob", back_populates="ai_runs")
    provider_config: Mapped[Optional["AIProviderConfiguration"]] = relationship("AIProviderConfiguration", back_populates="ai_runs")
