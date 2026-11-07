from typing import Generic, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    success: bool = True
    message: Optional[str] = None
    data: Optional[T] = None


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str
    environment: str
    database: str
    timestamp: str
