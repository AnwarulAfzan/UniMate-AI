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


class GeneratedFileResponse(BaseModel):
    id: str
    assignment_id: str
    version_number: int
    file_type: str
    filename: str
    sha256_checksum: str
    content_summary: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClarifyRequest(BaseModel):
    clarification: str


class WorkflowActionResponse(BaseModel):
    assignment_id: str
    status: str
    message: Optional[str] = None
    task_specification: Optional[Dict[str, Any]] = None
    is_ambiguous: Optional[bool] = None
    clarification_prompt: Optional[str] = None
    files_count: Optional[int] = None
    files: Optional[List[Dict[str, Any]]] = None
