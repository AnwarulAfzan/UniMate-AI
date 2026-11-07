from typing import List, Optional
from pydantic import BaseModel
from app.schemas.assignment import AssignmentResponse


class DashboardStatsResponse(BaseModel):
    total_assignments: int = 0
    new_assignments: int = 0
    in_progress_assignments: int = 0
    ready_for_approval: int = 0
    submitted_assignments: int = 0
    failed_assignments: int = 0
    active_courses_count: int = 0
    lms_connected: bool = False
    recent_assignments: List[AssignmentResponse] = []
