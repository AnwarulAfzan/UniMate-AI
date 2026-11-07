from app.schemas.common import APIResponse, HealthResponse
from app.schemas.user import UserCreate, UserLogin, UserResponse, Token, TokenPayload
from app.schemas.assignment import AssignmentResponse, AssignmentDetailResponse, AssignmentFileResponse
from app.schemas.lms import LMSConnectionCreate, LMSConnectionResponse, CourseResponse
from app.schemas.dashboard import DashboardStatsResponse
from app.schemas.ai import (
    AIProviderConfigCreate,
    AIProviderConfigResponse,
    AITestRequest,
    AITestResponse,
    AIUsageMetricsResponse,
)

__all__ = [
    "APIResponse",
    "HealthResponse",
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "Token",
    "TokenPayload",
    "AssignmentResponse",
    "AssignmentDetailResponse",
    "AssignmentFileResponse",
    "LMSConnectionCreate",
    "LMSConnectionResponse",
    "CourseResponse",
    "DashboardStatsResponse",
    "AIProviderConfigCreate",
    "AIProviderConfigResponse",
    "AITestRequest",
    "AITestResponse",
    "AIUsageMetricsResponse",
]
