from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LMSUserInfo(BaseModel):
    user_id: str
    username: str
    fullname: str
    sitename: Optional[str] = None
    siteurl: Optional[str] = None
    release: Optional[str] = None


class LMSCourse(BaseModel):
    id: str
    shortname: str
    fullname: str
    idnumber: Optional[str] = None
    summary: Optional[str] = None
    startdate: Optional[datetime] = None
    enddate: Optional[datetime] = None


class LMSAttachment(BaseModel):
    filename: str
    fileurl: str
    filesize: int = 0
    mimetype: Optional[str] = None
    timemodified: Optional[datetime] = None


class LMSAssignment(BaseModel):
    id: str
    course_id: str
    name: str
    intro: Optional[str] = None  # HTML intro
    introtext: Optional[str] = None  # Cleaned plain text
    duedate: Optional[datetime] = None
    cutoffdate: Optional[datetime] = None
    grading_due: Optional[datetime] = None
    attachments: List[LMSAttachment] = []
    configs: Dict[str, Any] = Field(default_factory=dict)
    timemodified: Optional[datetime] = None


class LMSSubmissionStatus(BaseModel):
    assignment_id: str
    has_submission: bool = False
    status: str = "new"  # new, submitted, draft, reopened
    grading_status: str = "notgraded"  # notgraded, graded
    submitted_at: Optional[datetime] = None
    last_modified: Optional[datetime] = None
    submitted_files: List[Dict[str, Any]] = []


class BaseLMSClient(ABC):
    """Abstract base class for all Learning Management System (LMS) clients."""

    @abstractmethod
    async def validate_connection(self) -> LMSUserInfo:
        """Validate authentication credentials and fetch site/user info."""
        pass

    @abstractmethod
    async def get_enrolled_courses(self) -> List[LMSCourse]:
        """Fetch all courses the authenticated student is currently enrolled in."""
        pass

    @abstractmethod
    async def get_assignments(self, course_ids: Optional[List[str]] = None) -> List[LMSAssignment]:
        """Fetch assignments for specified courses (or all enrolled courses if None)."""
        pass

    @abstractmethod
    async def download_file(self, file_url: str, destination_path: str) -> str:
        """Download an attachment securely and return its SHA-256 checksum."""
        pass

    @abstractmethod
    async def get_submission_status(self, assignment_id: str) -> LMSSubmissionStatus:
        """Retrieve submission and grading status for a specific assignment."""
        pass

    @abstractmethod
    async def upload_file(self, file_path: str, filename: Optional[str] = None) -> int:
        """Upload a deliverable file to the LMS user draft area and return the draft item ID."""
        pass

    @abstractmethod
    async def submit_assignment(self, assignment_id: str, draft_item_id: int) -> Dict[str, Any]:
        """Submit the uploaded deliverable file for grading on the LMS platform."""
        pass
