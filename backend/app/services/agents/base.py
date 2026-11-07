from abc import ABC, abstractmethod
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.ai.manager import AIModelManager


class BaseAgent(ABC):
    """Abstract base class for all UniMate autonomous multi-agent workers."""

    def __init__(self, model_manager: AIModelManager):
        self.model_manager = model_manager

    @property
    @abstractmethod
    def agent_name(self) -> str:
        """Name of the autonomous agent."""
        pass
