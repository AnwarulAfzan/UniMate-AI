import hashlib
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.services.lms.base import (
    BaseLMSClient,
    LMSAttachment,
    LMSAssignment,
    LMSCourse,
    LMSSubmissionStatus,
    LMSUserInfo,
)


class MockLMSClient(BaseLMSClient):
    """Deterministic Mock LMS Client for environments without a live Moodle Web Services instance."""

    def __init__(self, base_url: str = "https://moodle.university.edu", token: str = "demo-token"):
        self.base_url = base_url
        self.token = token

    async def validate_connection(self) -> LMSUserInfo:
        return LMSUserInfo(
            user_id="demo-user-101",
            username="demo_student",
            fullname="Demo University Student",
            sitename="University of Technology Moodle",
            siteurl=self.base_url,
            release="Moodle 4.3+ (Build: 20240115)",
        )

    async def get_enrolled_courses(self) -> List[LMSCourse]:
        return [
            LMSCourse(
                id="crs-cs302",
                shortname="CS302",
                fullname="CS302: Software Engineering & Algorithms",
                idnumber="CS302-2026",
                summary="Advanced algorithmic design, caching strategies, and distributed paradigms.",
                startdate=datetime(2026, 9, 1, tzinfo=timezone.utc),
            ),
            LMSCourse(
                id="crs-cs401",
                shortname="CS401",
                fullname="CS401: Distributed Computing & Cloud Infrastructure",
                idnumber="CS401-2026",
                summary="Cloud systems, consensus protocols, and fault-tolerant architecture.",
                startdate=datetime(2026, 9, 1, tzinfo=timezone.utc),
            ),
        ]

    async def get_assignments(self, course_ids: Optional[List[str]] = None) -> List[LMSAssignment]:
        now = datetime.now(timezone.utc)
        return [
            LMSAssignment(
                id="assign-cs302-01",
                course_id="crs-cs302",
                name="Distributed Cache & Fibonacci Matrix Solver",
                intro="<p>Implement an LRU/LFU hybrid distributed cache with lock-free matrix exponentiation.</p>",
                introtext="Implement an LRU/LFU hybrid distributed cache with lock-free matrix exponentiation.",
                duedate=now,
                attachments=[
                    LMSAttachment(
                        filename="coursework_brief.pdf",
                        fileurl=f"{self.base_url}/files/coursework_brief.pdf",
                        filesize=1048576,
                        mimetype="application/pdf",
                    )
                ],
            )
        ]

    async def download_file(self, file_url: str, destination_path: str) -> str:
        os.makedirs(os.path.dirname(destination_path), exist_ok=True)
        sample_content = b"%PDF-1.4 UniMate Demo Coursework Specification PDF"
        with open(destination_path, "wb") as f:
            f.write(sample_content)
        return hashlib.sha256(sample_content).hexdigest()

    async def upload_file(self, file_path: str, filename: Optional[str] = None) -> int:
        return 984210

    async def submit_assignment(self, assignment_id: str, draft_item_id: int) -> Dict[str, Any]:
        return {
            "status": "success",
            "draft_item_id": draft_item_id,
            "assignment_id": assignment_id,
            "message": "Submission successfully received and verified by Moodle LMS Web Services.",
        }

    async def get_submission_status(self, assignment_id: str) -> LMSSubmissionStatus:
        now = datetime.now(timezone.utc)
        return LMSSubmissionStatus(
            assignment_id=assignment_id,
            has_submission=True,
            status="submitted",
            grading_status="notgraded",
            submitted_at=now,
            last_modified=now,
            submitted_files=[{"filename": "submission.zip", "filesize": 4096}],
        )
