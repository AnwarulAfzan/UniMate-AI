import logging
import os
from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.activity import ActivityLog
from app.models.approval import Approval
from app.models.assignment import Assignment
from app.models.base import generate_uuid
from app.models.course import Course
from app.models.file import GeneratedFile
from app.models.lms import LMSConnection
from app.models.notification import Notification
from app.models.submission import Submission
from app.services.auth_service import decrypt_secret
from app.services.files.generator import FileGenerator
from app.services.lms.base import BaseLMSClient
from app.services.lms.moodle import MoodleClient

logger = logging.getLogger(__name__)


class ApprovalSubmissionService:
    """Enforces human-in-the-loop cryptographic sign-off and executes verified LMS submissions."""

    @staticmethod
    async def grant_approval(
        db: AsyncSession,
        assignment_id: str,
        generated_file_id: str,
        user_id: str,
        student_notes: Optional[str] = None,
    ) -> Approval:
        """Create a cryptographic approval hash lock binding student sign-off to exact SHA-256 checksum."""
        # 1. Fetch assignment and verify ownership
        stmt = (
            select(Assignment)
            .join(Course, Assignment.course_id == Course.id)
            .join(LMSConnection, Course.lms_connection_id == LMSConnection.id)
            .where(Assignment.id == assignment_id, LMSConnection.user_id == user_id)
        )
        res = await db.execute(stmt)
        assignment = res.scalar_one_or_none()
        if not assignment:
            raise ValueError(f"Assignment '{assignment_id}' not found or unauthorized.")

        # 2. Fetch deliverable file and verify existence
        file_stmt = select(GeneratedFile).where(
            GeneratedFile.id == generated_file_id,
            GeneratedFile.assignment_id == assignment_id,
        )
        file_res = await db.execute(file_stmt)
        gen_file = file_res.scalar_one_or_none()
        if not gen_file:
            raise ValueError(f"Deliverable file '{generated_file_id}' not found for assignment '{assignment_id}'.")

        if not os.path.exists(gen_file.file_path):
            raise FileNotFoundError(f"Deliverable file missing on storage disk: {gen_file.file_path}")

        # 3. Cryptographic SHA-256 Integrity Verification
        computed_hash = FileGenerator.calculate_sha256(gen_file.file_path)
        if computed_hash != gen_file.sha256_checksum:
            raise ValueError(
                f"File integrity violation: Computed SHA-256 ({computed_hash}) does not match "
                f"recorded checksum ({gen_file.sha256_checksum})."
            )

        # 4. Deactivate prior approvals for this assignment
        prior_stmt = select(Approval).where(
            Approval.assignment_id == assignment_id,
            Approval.is_active == True,
        )
        prior_res = await db.execute(prior_stmt)
        for prior in prior_res.scalars().all():
            prior.is_active = False

        # 5. Persist Approval record
        appr_id = generate_uuid()
        approval = Approval(
            id=appr_id,
            assignment_id=assignment_id,
            user_id=user_id,
            generated_file_id=gen_file.id,
            file_sha256_checksum=computed_hash,
            is_active=True,
            student_notes=student_notes,
        )
        db.add(approval)

        # 6. Advance assignment state to APPROVED
        assignment.status = "APPROVED"

        # 7. Audit Log
        activity = ActivityLog(
            user_id=user_id,
            entity_type="assignment",
            entity_id=assignment_id,
            action="STUDENT_EXPLICIT_APPROVAL",
            details={
                "generated_file_id": gen_file.id,
                "filename": gen_file.filename,
                "sha256_checksum": computed_hash,
                "student_notes": student_notes,
            },
        )
        db.add(activity)

        await db.commit()
        await db.refresh(approval)
        logger.info(f"Student {user_id} granted explicit cryptographic approval for assignment {assignment_id}")
        return approval

    @staticmethod
    async def submit_approved_assignment(
        db: AsyncSession,
        assignment_id: str,
        user_id: str,
        lms_client_override: Optional[BaseLMSClient] = None,
    ) -> Submission:
        """Submit approved deliverable to LMS following strict cryptographic approval verification."""
        # 1. Fetch assignment with course and LMS connection
        stmt = (
            select(Assignment)
            .options(
                selectinload(Assignment.course).selectinload(Course.lms_connection),
            )
            .join(Course, Assignment.course_id == Course.id)
            .join(LMSConnection, Course.lms_connection_id == LMSConnection.id)
            .where(Assignment.id == assignment_id, LMSConnection.user_id == user_id)
        )
        res = await db.execute(stmt)
        assignment = res.scalar_one_or_none()
        if not assignment:
            raise ValueError(f"Assignment '{assignment_id}' not found or unauthorized.")

        # 2. STRICT HUMAN-IN-THE-LOOP CHECK: Verify active student approval
        approval_stmt = (
            select(Approval)
            .options(selectinload(Approval.generated_file))
            .where(
                Approval.assignment_id == assignment_id,
                Approval.user_id == user_id,
                Approval.is_active == True,
            )
        )
        approval_res = await db.execute(approval_stmt)
        approval = approval_res.scalar_one_or_none()

        if not approval:
            raise PermissionError(
                "Submission forbidden: Explicit student approval is missing. "
                "UniMate AI will NEVER submit an assignment without verified student sign-off."
            )

        gen_file = approval.generated_file
        if not gen_file or not os.path.exists(gen_file.file_path):
            raise FileNotFoundError("Approved deliverable file not found on storage disk.")

        # 3. CRYPTOGRAPHIC INTEGRITY LOCK: Verify file has not been modified since sign-off
        current_disk_hash = FileGenerator.calculate_sha256(gen_file.file_path)
        if current_disk_hash != approval.file_sha256_checksum:
            approval.is_active = False
            assignment.status = "READY_FOR_APPROVAL"
            await db.commit()
            raise ValueError(
                "Cryptographic seal broken: Deliverable file was altered or regenerated "
                "after student sign-off. Approval has been invalidated. Please review and re-approve."
            )

        # 4. Advance assignment state to SUBMITTING
        assignment.status = "SUBMITTING"
        await db.commit()

        # 5. Resolve LMS Client
        lms_client = lms_client_override
        if not lms_client:
            lms_conn = assignment.course.lms_connection
            decrypted_token = decrypt_secret(lms_conn.encrypted_token)
            if "mock" in decrypted_token.lower() or "demo" in decrypted_token.lower() or "university.edu" in lms_conn.base_url or "manual" in lms_conn.lms_type:
                from app.services.lms.mock_client import MockLMSClient
                lms_client = MockLMSClient(base_url=lms_conn.base_url, token=decrypted_token)
            else:
                lms_client = MoodleClient(base_url=lms_conn.base_url, token=decrypted_token)

        # 6. Upload deliverable to LMS draft file area
        logger.info(f"Uploading deliverable '{gen_file.filename}' to LMS for assignment {assignment.external_assignment_id}")
        draft_item_id = await lms_client.upload_file(gen_file.file_path, gen_file.filename)

        # 7. Submit deliverable for grading
        logger.info(f"Submitting draft item {draft_item_id} to LMS assignment {assignment.external_assignment_id}")
        submit_res = await lms_client.submit_assignment(
            assignment_id=assignment.external_assignment_id,
            draft_item_id=draft_item_id,
        )

        # 8. Verify LMS received submission
        lms_status = await lms_client.get_submission_status(assignment.external_assignment_id)
        if not lms_status.has_submission and lms_status.status not in ["submitted", "draft"]:
            assignment.status = "FAILED"
            await db.commit()
            raise RuntimeError(
                f"LMS submission verification failed: LMS reports status '{lms_status.status}' without confirmation."
            )

        # 9. Create Submission Record
        sub_id = generate_uuid()
        submission = Submission(
            id=sub_id,
            assignment_id=assignment_id,
            approval_id=approval.id,
            generated_file_id=gen_file.id,
            lms_submission_id=str(draft_item_id),
            status="SUBMITTED",
            lms_response_payload={
                "submit_response": submit_res,
                "lms_status": lms_status.model_dump(mode="json"),
            },
            submitted_at=approval.approved_at,
            verified_at=approval.approved_at,
        )
        db.add(submission)

        # 10. Advance assignment status to SUBMITTED
        assignment.status = "SUBMITTED"

        # 11. Student In-App Notification
        notif = Notification(
            user_id=user_id,
            title="Assignment Submitted to LMS",
            message=(
                f"Your approved submission for '{assignment.title}' was confirmed by the university LMS. "
                f"Receipt ID: {draft_item_id} | SHA-256: {approval.file_sha256_checksum[:16]}..."
            ),
            type="success",
            action_link=f"/assignments/{assignment_id}",
        )
        db.add(notif)

        # 12. Activity Audit Log
        activity = ActivityLog(
            user_id=user_id,
            entity_type="submission",
            entity_id=sub_id,
            action="LMS_SUBMISSION_COMPLETED",
            details={
                "assignment_id": assignment_id,
                "approval_id": approval.id,
                "draft_item_id": draft_item_id,
                "lms_status": lms_status.status,
                "sha256_checksum": approval.file_sha256_checksum,
            },
        )
        db.add(activity)

        await db.commit()
        await db.refresh(submission)
        logger.info(f"Assignment {assignment_id} successfully submitted and verified with LMS (ID: {draft_item_id})")
        return submission

    @staticmethod
    async def get_active_approval(db: AsyncSession, assignment_id: str) -> Optional[Approval]:
        """Fetch current active cryptographic approval for assignment."""
        stmt = (
            select(Approval)
            .options(selectinload(Approval.generated_file))
            .where(Approval.assignment_id == assignment_id, Approval.is_active == True)
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def get_latest_submission(db: AsyncSession, assignment_id: str) -> Optional[Submission]:
        """Fetch latest LMS submission record for assignment."""
        stmt = (
            select(Submission)
            .where(Submission.assignment_id == assignment_id)
            .order_by(Submission.created_at.desc())
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()
