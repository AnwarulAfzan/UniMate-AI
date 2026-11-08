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


class AssignmentManualCreate(BaseModel):
    title: str
    course_name: str
    course_code: Optional[str] = "CS-AUTO"
    description_text: str
    deadline: Optional[datetime] = None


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


class ReviewResultResponse(BaseModel):
    id: str
    generated_file_id: str
    iteration: int
    is_passed: bool
    quality_score: float
    rubric_evaluation: List[Dict[str, Any]]
    code_test_results: Optional[Dict[str, Any]] = None
    math_validation_results: Optional[Dict[str, Any]] = None
    detected_flaws: Optional[List[Dict[str, Any]]] = None
    reviewer_agent_comments: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VerificationActionResponse(BaseModel):
    assignment_id: str
    status: str
    is_passed: bool
    quality_score: float
    iterations_used: int
    max_iterations: int
    review_id: Optional[str] = None
    message: Optional[str] = None
    sandbox_results: Optional[Dict[str, Any]] = None
    evaluation: Optional[Dict[str, Any]] = None


class ApprovalRequest(BaseModel):
    generated_file_id: str
    student_notes: Optional[str] = None


class ApprovalResponse(BaseModel):
    id: str
    assignment_id: str
    user_id: str
    generated_file_id: str
    file_sha256_checksum: str
    is_active: bool
    student_notes: Optional[str] = None
    approved_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SubmissionResponse(BaseModel):
    id: str
    assignment_id: str
    approval_id: str
    generated_file_id: str
    lms_submission_id: Optional[str] = None
    status: str
    lms_response_payload: Optional[Dict[str, Any]] = None
    submitted_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
