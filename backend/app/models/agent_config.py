from typing import Optional, TYPE_CHECKING
from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.base import UUIDMixin, TimestampMixin, GUID

if TYPE_CHECKING:
    from app.models.ai import AIProviderConfiguration


class AgentConfiguration(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "agent_configurations"

    agent_name: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    system_prompt_template: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_model_id: Mapped[Optional[str]] = mapped_column(GUID(), ForeignKey("ai_provider_configurations.id", ondelete="SET NULL"), nullable=True)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    # Relationships
    preferred_model: Mapped[Optional["AIProviderConfiguration"]] = relationship("AIProviderConfiguration")
