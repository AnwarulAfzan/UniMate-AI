from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class AssignmentFileResponse(BaseModel):
    id: str
    filename: str
    file_size_bytes: int
    mime_type: Optional[str] = None
    sha256_checksum: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssignmentBase(BaseModel):
    title: str
    description_text: Optional[str] = None
    deadline: Optional[datetime] = None
    status: str
    category: Optional[str] = None


class AssignmentResponse(AssignmentBase):
    id: str
    course_id: str
    course_name: Optional[str] = None
    course_code: Optional[str] = None
    external_assignment_id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssignmentDetailResponse(AssignmentResponse):
    description_html: Optional[str] = None
    task_specification: Optional[Dict[str, Any]] = None
    needs_clarification_prompt: Optional[str] = None
    student_clarification_response: Optional[str] = None
    files: List[AssignmentFileResponse] = []

    model_config = ConfigDict(from_attributes=True)
