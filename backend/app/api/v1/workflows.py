import mimetypes
import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_current_user_flexible, get_db
from app.models.assignment import Assignment
from app.models.course import Course
from app.models.file import GeneratedFile
from app.models.lms import LMSConnection
from app.models.review import ReviewResult
from app.models.user import User
from app.schemas.assignment import (
    ApprovalRequest,
    ApprovalResponse,
    ClarifyRequest,
    GeneratedFileResponse,
    ReviewResultResponse,
    SubmissionResponse,
    VerificationActionResponse,
    WorkflowActionResponse,
)
from app.services.agents.orchestrator import GenerationOrchestrator
from app.services.agents.verifier import VerificationOrchestrator
from app.services.approval.submission_service import ApprovalSubmissionService

router = APIRouter(prefix="/workflows", tags=["Workflows"])


async def _get_authorized_assignment(
    assignment_id: str, user_id: str, db: AsyncSession
) -> Assignment:
    """Ensure the assignment belongs to an enrolled course of the authenticated user."""
    stmt = (
        select(Assignment)
        .join(Course, Assignment.course_id == Course.id)
        .join(LMSConnection, Course.lms_connection_id == LMSConnection.id)
        .where(Assignment.id == assignment_id, LMSConnection.user_id == user_id)
    )
    res = await db.execute(stmt)
    assignment = res.scalar_one_or_none()
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Assignment with ID '{assignment_id}' not found or unauthorized.",
        )
    return assignment


@router.post("/{assignment_id}/analyze", response_model=WorkflowActionResponse)
async def analyze_assignment_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger requirement extraction and ambiguity detection."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    orchestrator = GenerationOrchestrator(db=db)
    result = await orchestrator.analyze_assignment(assignment_id)
    return WorkflowActionResponse(
        assignment_id=assignment_id,
        status=result.get("status", "ANALYZED"),
        is_ambiguous=result.get("is_ambiguous", False),
        clarification_prompt=result.get("clarification_prompt"),
        task_specification=result.get("task_specification"),
    )


@router.post("/{assignment_id}/clarify", response_model=WorkflowActionResponse)
async def clarify_assignment_endpoint(
    assignment_id: str,
    payload: ClarifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit student clarifications when instructions are ambiguous, resuming workflow."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    orchestrator = GenerationOrchestrator(db=db)
    result = await orchestrator.clarify_assignment(assignment_id, payload.clarification)
    return WorkflowActionResponse(
        assignment_id=assignment_id,
        status=result.get("status", "DOWNLOADED"),
        is_ambiguous=False,
        task_specification=result.get("task_specification"),
        message="Clarification applied successfully.",
    )


@router.post("/{assignment_id}/generate", response_model=WorkflowActionResponse)
async def generate_assignment_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger autonomous multi-agent solution generation."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    orchestrator = GenerationOrchestrator(db=db)
    result = await orchestrator.generate_assignment(assignment_id)
    return WorkflowActionResponse(
        assignment_id=assignment_id,
        status=result.get("status", "TESTING"),
        message=result.get("message"),
        clarification_prompt=result.get("clarification_prompt"),
        files_count=result.get("files_count"),
        files=result.get("files"),
    )


@router.get("/{assignment_id}/files", response_model=List[GeneratedFileResponse])
async def list_generated_files_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all generated deliverable files, sorted by version descending."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    stmt = (
        select(GeneratedFile)
        .where(GeneratedFile.assignment_id == assignment_id)
        .order_by(GeneratedFile.version_number.desc(), GeneratedFile.created_at.asc())
    )
    res = await db.execute(stmt)
    files = res.scalars().all()
    return files


@router.get("/{assignment_id}/files/{file_id}/download")
async def download_generated_file_endpoint(
    assignment_id: str,
    file_id: str,
    current_user: User = Depends(get_current_user_flexible),
    db: AsyncSession = Depends(get_db),
):
    """Download a specific generated deliverable with proper headers."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    stmt = select(GeneratedFile).where(
        GeneratedFile.id == file_id, GeneratedFile.assignment_id == assignment_id
    )
    res = await db.execute(stmt)
    file_record = res.scalar_one_or_none()
    if not file_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File '{file_id}' not found for assignment '{assignment_id}'.",
        )

    if not os.path.exists(file_record.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deliverable file does not exist on storage disk.",
        )

    media_type, _ = mimetypes.guess_type(file_record.filename)
    if not media_type:
        media_type = "application/octet-stream"

    return FileResponse(
        path=file_record.file_path,
        filename=file_record.filename,
        media_type=media_type,
        content_disposition_type="attachment",
    )


@router.post("/{assignment_id}/verify", response_model=VerificationActionResponse)
async def verify_assignment_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger independent QA verification, sandbox test execution, and limited self-correction."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    verifier = VerificationOrchestrator(db=db)
    result = await verifier.verify_and_improve(assignment_id)
    return VerificationActionResponse(
        assignment_id=assignment_id,
        status=result.get("status", "READY_FOR_APPROVAL"),
        is_passed=result.get("is_passed", False),
        quality_score=float(result.get("quality_score", 0.0)),
        iterations_used=result.get("iterations_used", 1),
        max_iterations=result.get("max_iterations", 3),
        review_id=result.get("review_id"),
        message=result.get("message"),
        sandbox_results=result.get("sandbox_results"),
        evaluation=result.get("evaluation"),
    )


@router.get("/{assignment_id}/reviews", response_model=List[ReviewResultResponse])
async def list_assignment_reviews_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all independent QA reviews conducted for this assignment, latest first."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    stmt = (
        select(ReviewResult)
        .join(GeneratedFile, ReviewResult.generated_file_id == GeneratedFile.id)
        .where(GeneratedFile.assignment_id == assignment_id)
        .order_by(ReviewResult.created_at.desc(), ReviewResult.iteration.desc())
    )
    res = await db.execute(stmt)
    reviews = res.scalars().all()
    return reviews


@router.post("/{assignment_id}/approve", response_model=ApprovalResponse)
async def approve_assignment_endpoint(
    assignment_id: str,
    payload: ApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Grant explicit student cryptographic approval binding sign-off to deliverable SHA-256."""
    try:
        approval = await ApprovalSubmissionService.grant_approval(
            db=db,
            assignment_id=assignment_id,
            generated_file_id=payload.generated_file_id,
            user_id=current_user.id,
            student_notes=payload.student_notes,
        )
        return approval
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{assignment_id}/submit", response_model=SubmissionResponse)
async def submit_assignment_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Execute authenticated LMS submission with cryptographic hash lock check and verification."""
    try:
        submission = await ApprovalSubmissionService.submit_approved_assignment(
            db=db,
            assignment_id=assignment_id,
            user_id=current_user.id,
        )
        return submission
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


@router.get("/{assignment_id}/approval", response_model=Optional[ApprovalResponse])
async def get_active_approval_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetch current active cryptographic approval for assignment."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    return await ApprovalSubmissionService.get_active_approval(db, assignment_id)


@router.get("/{assignment_id}/submission", response_model=Optional[SubmissionResponse])
async def get_latest_submission_endpoint(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetch latest confirmed LMS submission record for assignment."""
    await _get_authorized_assignment(assignment_id, current_user.id, db)
    return await ApprovalSubmissionService.get_latest_submission(db, assignment_id)
