import os
import tempfile
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity import ActivityLog
from app.models.approval import Approval
from app.models.assignment import Assignment
from app.models.course import Course
from app.models.file import GeneratedFile
from app.models.lms import LMSConnection
from app.models.notification import Notification
from app.models.submission import Submission
from app.models.user import User
from app.services.approval.submission_service import ApprovalSubmissionService
from app.services.auth_service import create_access_token, encrypt_secret, hash_password
from app.services.files.generator import FileGenerator
from app.services.lms.base import BaseLMSClient, LMSCourse, LMSSubmissionStatus, LMSUserInfo


class MockSubmissionLMSClient(BaseLMSClient):
    """Deterministic LMS client simulating Moodle file upload, submission, and verification."""

    def __init__(self, should_fail_verification: bool = False):
        self.should_fail_verification = should_fail_verification
        self.uploaded_files = []
        self.submitted_assign_ids = []

    async def validate_connection(self) -> LMSUserInfo:
        return LMSUserInfo(user_id="123", username="alex", fullname="Alex Mercer")

    async def get_enrolled_courses(self):
        return []

    async def get_assignments(self, course_ids=None):
        return []

    async def download_file(self, file_url: str, destination_path: str) -> str:
        return "mock_hash"

    async def upload_file(self, file_path: str, filename=None) -> int:
        self.uploaded_files.append(file_path)
        return 778899  # Mock draft item id

    async def submit_assignment(self, assignment_id: str, draft_item_id: int):
        self.submitted_assign_ids.append(assignment_id)
        return {"status": "success", "draft_item_id": draft_item_id}

    async def get_submission_status(self, assignment_id: str) -> LMSSubmissionStatus:
        if self.should_fail_verification:
            return LMSSubmissionStatus(
                assignment_id=assignment_id,
                has_submission=False,
                status="new",
            )
        return LMSSubmissionStatus(
            assignment_id=assignment_id,
            has_submission=True,
            status="submitted",
            grading_status="notgraded",
        )


@pytest.fixture
async def setup_assignment_for_submission(db_session: AsyncSession):
    user = User(
        email="student_sub@university.edu",
        hashed_password=hash_password("SafePassword123!"),
        full_name="Ada Lovelace",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    conn = LMSConnection(
        user_id=user.id,
        lms_type="moodle",
        base_url="https://moodle.university.edu",
        encrypted_token=encrypt_secret("test-moodle-token"),
        is_active=True,
    )
    db_session.add(conn)
    await db_session.commit()
    await db_session.refresh(conn)

    course = Course(
        lms_connection_id=conn.id,
        external_course_id="CS-999",
        course_name="Compiler Construction",
        course_code="CS-999",
        is_monitored=True,
    )
    db_session.add(course)
    await db_session.commit()
    await db_session.refresh(course)

    assignment = Assignment(
        course_id=course.id,
        external_assignment_id="ASSIGN_COMP_101",
        title="LLVM IR Optimization Pass",
        description_text="Implement dead code elimination pass.",
        status="READY_FOR_APPROVAL",
    )
    db_session.add(assignment)
    await db_session.commit()
    await db_session.refresh(assignment)

    # Materialize real generated deliverable file on disk
    file_info = FileGenerator.generate_source_code_file(
        assignment_id=assignment.id,
        filename="dce_pass.cpp",
        code_content="// Dead Code Elimination Pass\nint main() { return 0; }\n",
        version=1,
    )

    gen_file = GeneratedFile(
        assignment_id=assignment.id,
        version_number=1,
        file_type="cpp",
        filename=file_info["filename"],
        file_path=file_info["file_path"],
        sha256_checksum=file_info["sha256_checksum"],
        content_summary="C++ optimization pass",
    )
    db_session.add(gen_file)
    await db_session.commit()
    await db_session.refresh(gen_file)

    return {
        "user": user,
        "conn": conn,
        "course": course,
        "assignment": assignment,
        "file": gen_file,
    }


# --- 1. CRYPTOGRAPHIC APPROVAL HASH LOCK TESTS ---

@pytest.mark.asyncio
async def test_grant_approval_success(db_session: AsyncSession, setup_assignment_for_submission):
    user = setup_assignment_for_submission["user"]
    assign = setup_assignment_for_submission["assignment"]
    gen_file = setup_assignment_for_submission["file"]

    approval = await ApprovalSubmissionService.grant_approval(
        db=db_session,
        assignment_id=assign.id,
        generated_file_id=gen_file.id,
        user_id=user.id,
        student_notes="Verified LLVM AST traversal and benchmark metrics.",
    )

    assert approval.id is not None
    assert approval.is_active is True
    assert approval.file_sha256_checksum == gen_file.sha256_checksum
    assert approval.student_notes == "Verified LLVM AST traversal and benchmark metrics."

    await db_session.refresh(assign)
    assert assign.status == "APPROVED"

    # Verify ActivityLog
    log_stmt = select(ActivityLog).where(ActivityLog.entity_id == assign.id)
    log_res = await db_session.execute(log_stmt)
    logs = log_res.scalars().all()
    assert any(l.action == "STUDENT_EXPLICIT_APPROVAL" for l in logs)


@pytest.mark.asyncio
async def test_grant_approval_file_tampering_detected(db_session: AsyncSession, setup_assignment_for_submission):
    user = setup_assignment_for_submission["user"]
    assign = setup_assignment_for_submission["assignment"]
    gen_file = setup_assignment_for_submission["file"]

    # Tamper with file content on disk so hash differs from database record
    with open(gen_file.file_path, "w", encoding="utf-8") as f:
        f.write("// Tampered content!!\n")

    with pytest.raises(ValueError, match="File integrity violation"):
        await ApprovalSubmissionService.grant_approval(
            db=db_session,
            assignment_id=assign.id,
            generated_file_id=gen_file.id,
            user_id=user.id,
        )


@pytest.mark.asyncio
async def test_tampering_after_approval_invalidates_submission(db_session: AsyncSession, setup_assignment_for_submission):
    user = setup_assignment_for_submission["user"]
    assign = setup_assignment_for_submission["assignment"]
    gen_file = setup_assignment_for_submission["file"]

    # 1. Grant valid approval
    approval = await ApprovalSubmissionService.grant_approval(
        db=db_session,
        assignment_id=assign.id,
        generated_file_id=gen_file.id,
        user_id=user.id,
    )
    assert approval.is_active is True

    # 2. Tamper with file on disk after approval
    with open(gen_file.file_path, "a", encoding="utf-8") as f:
        f.write("// Unauthorized modification after approval\n")

    # 3. Attempt submission -> Must fail and break cryptographic lock
    mock_lms = MockSubmissionLMSClient()
    with pytest.raises(ValueError, match="Cryptographic seal broken"):
        await ApprovalSubmissionService.submit_approved_assignment(
            db=db_session,
            assignment_id=assign.id,
            user_id=user.id,
            lms_client_override=mock_lms,
        )

    # Verify approval was revoked
    await db_session.refresh(approval)
    assert approval.is_active is False
    await db_session.refresh(assign)
    assert assign.status == "READY_FOR_APPROVAL"


# --- 2. STRICT HUMAN-IN-THE-LOOP TESTS ---

@pytest.mark.asyncio
async def test_submission_strictly_forbidden_without_student_approval(db_session: AsyncSession, setup_assignment_for_submission):
    user = setup_assignment_for_submission["user"]
    assign = setup_assignment_for_submission["assignment"]

    mock_lms = MockSubmissionLMSClient()

    # Attempting to submit without approval must throw PermissionError
    with pytest.raises(PermissionError, match="Explicit student approval is missing"):
        await ApprovalSubmissionService.submit_approved_assignment(
            db=db_session,
            assignment_id=assign.id,
            user_id=user.id,
            lms_client_override=mock_lms,
        )

    assert len(mock_lms.submitted_assign_ids) == 0


# --- 3. END-TO-END LMS SUBMISSION & VERIFICATION PIPELINE TESTS ---

@pytest.mark.asyncio
async def test_full_lms_submission_and_verification_pipeline(db_session: AsyncSession, setup_assignment_for_submission):
    user = setup_assignment_for_submission["user"]
    assign = setup_assignment_for_submission["assignment"]
    gen_file = setup_assignment_for_submission["file"]

    # 1. Student explicitly approves
    approval = await ApprovalSubmissionService.grant_approval(
        db=db_session,
        assignment_id=assign.id,
        generated_file_id=gen_file.id,
        user_id=user.id,
        student_notes="Final approval for submission to Moodle.",
    )

    # 2. Submit to LMS
    mock_lms = MockSubmissionLMSClient()
    submission = await ApprovalSubmissionService.submit_approved_assignment(
        db=db_session,
        assignment_id=assign.id,
        user_id=user.id,
        lms_client_override=mock_lms,
    )

    # 3. Verify submission results
    assert submission.status == "SUBMITTED"
    assert submission.lms_submission_id == "778899"
    assert submission.verified_at is not None
    assert assign.status == "SUBMITTED"

    # Verify student notification created
    notif_stmt = select(Notification).where(Notification.user_id == user.id)
    notif_res = await db_session.execute(notif_stmt)
    notifications = notif_res.scalars().all()
    assert len(notifications) == 1
    assert "Submitted to LMS" in notifications[0].title
    assert "778899" in notifications[0].message

    # Verify Activity audit trail
    act_stmt = select(ActivityLog).where(ActivityLog.entity_id == submission.id)
    act_res = await db_session.execute(act_stmt)
    act_logs = act_res.scalars().all()
    assert len(act_logs) == 1
    assert act_logs[0].action == "LMS_SUBMISSION_COMPLETED"


# --- 4. PHASE 6 REST API ENDPOINT TESTS ---

@pytest.mark.asyncio
async def test_phase6_api_endpoints(client: AsyncClient, db_session: AsyncSession, setup_assignment_for_submission):
    user = setup_assignment_for_submission["user"]
    assign = setup_assignment_for_submission["assignment"]
    gen_file = setup_assignment_for_submission["file"]

    token = create_access_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. POST /api/v1/workflows/{id}/approve
    approve_resp = await client.post(
        f"/api/v1/workflows/{assign.id}/approve",
        headers=headers,
        json={
            "generated_file_id": gen_file.id,
            "student_notes": "All unit tests pass and code verified.",
        },
    )
    assert approve_resp.status_code == 200
    approval_data = approve_resp.json()
    assert approval_data["is_active"] is True
    assert approval_data["file_sha256_checksum"] == gen_file.sha256_checksum

    # 2. GET /api/v1/workflows/{id}/approval
    get_app_resp = await client.get(f"/api/v1/workflows/{assign.id}/approval", headers=headers)
    assert get_app_resp.status_code == 200
    fetched_app = get_app_resp.json()
    assert fetched_app["id"] == approval_data["id"]

    # 3. GET /api/v1/workflows/{id}/submission (None before submission)
    pre_sub_resp = await client.get(f"/api/v1/workflows/{assign.id}/submission", headers=headers)
    assert pre_sub_resp.status_code == 200
    assert pre_sub_resp.json() is None
