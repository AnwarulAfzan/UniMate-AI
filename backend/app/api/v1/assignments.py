import hashlib
import logging
import os
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from sqlalchemy import select, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.api.deps import get_current_user, get_db
from app.config import settings
from app.models.assignment import Assignment, AssignmentFile
from app.models.base import generate_uuid
from app.models.course import Course
from app.models.lms import LMSConnection
from app.models.user import User
from app.schemas.assignment import (
    AssignmentDetailResponse,
    AssignmentFileResponse,
    AssignmentManualCreate,
    AssignmentResponse,
)
from app.services.auth_service import encrypt_secret

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assignments", tags=["Assignments"])


@router.get("/", response_model=List[AssignmentResponse])
async def list_assignments(
    status_filter: Optional[str] = Query(None, alias="status"),
    time_filter: Optional[str] = Query(None, alias="time_filter", description="'UPCOMING', 'PAST', or 'ALL'"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List assignments belonging to the student's monitored courses."""
    # Find all courses for current user
    lms_stmt = select(LMSConnection.id).where(LMSConnection.user_id == current_user.id)
    lms_res = await db.execute(lms_stmt)
    lms_ids = lms_res.scalars().all()
    if not lms_ids:
        return []

    course_stmt = select(Course.id).where(Course.lms_connection_id.in_(lms_ids))
    course_res = await db.execute(course_stmt)
    course_ids = course_res.scalars().all()
    if not course_ids:
        return []

    query = (
        select(Assignment)
        .where(Assignment.course_id.in_(course_ids))
        .options(selectinload(Assignment.course))
    )

    if status_filter:
        query = query.where(Assignment.status == status_filter)

    now = datetime.now(timezone.utc)
    if time_filter == "UPCOMING":
        query = query.where(
            or_(
                Assignment.deadline.is_(None),
                Assignment.deadline >= now
            )
        ).order_by(Assignment.deadline.asc().nulls_last())
    elif time_filter == "PAST":
        query = query.where(
            and_(
                Assignment.deadline.is_not(None),
                Assignment.deadline < now
            )
        ).order_by(Assignment.deadline.desc())
    else:
        query = query.order_by(Assignment.deadline.asc().nulls_last())

    result = await db.execute(query)
    assignments = result.scalars().all()

    return [
        AssignmentResponse(
            id=a.id,
            course_id=a.course_id,
            course_name=a.course.course_name if a.course else None,
            course_code=a.course.course_code if a.course else None,
            external_assignment_id=a.external_assignment_id,
            title=a.title,
            description_text=a.description_text,
            deadline=a.deadline,
            status=a.status,
            category=a.category,
            created_at=a.created_at,
            updated_at=a.updated_at,
        )
        for a in assignments
    ]


@router.get("/{assignment_id}", response_model=AssignmentDetailResponse)
async def get_assignment_detail(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full details of an assignment, including task specification and files."""
    query = (
        select(Assignment)
        .where(Assignment.id == assignment_id)
        .options(selectinload(Assignment.course), selectinload(Assignment.files))
    )
    res = await db.execute(query)
    assignment = res.scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")

    # Verify user ownership through course -> LMS connection
    lms_stmt = select(LMSConnection).where(
        LMSConnection.id == assignment.course.lms_connection_id,
        LMSConnection.user_id == current_user.id
    )
    lms_res = await db.execute(lms_stmt)
    if not lms_res.scalar_one_or_none() and not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this assignment")

    return AssignmentDetailResponse(
        id=assignment.id,
        course_id=assignment.course_id,
        course_name=assignment.course.course_name if assignment.course else None,
        course_code=assignment.course.course_code if assignment.course else None,
        external_assignment_id=assignment.external_assignment_id,
        title=assignment.title,
        description_html=assignment.description_html,
        description_text=assignment.description_text,
        deadline=assignment.deadline,
        status=assignment.status,
        category=assignment.category,
        task_specification=assignment.task_specification,
        needs_clarification_prompt=assignment.needs_clarification_prompt,
        student_clarification_response=assignment.student_clarification_response,
        files=assignment.files,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


@router.post("/manual", response_model=AssignmentDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_manual_assignment(
    assignment_in: AssignmentManualCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create an assignment directly from a coursework brief without requiring an external LMS connection."""
    # 1. Ensure a manual/direct coursework container exists for this user
    lms_stmt = select(LMSConnection).where(
        LMSConnection.user_id == current_user.id,
        LMSConnection.lms_type == "manual",
    )
    lms_res = await db.execute(lms_stmt)
    lms_conn = lms_res.scalar_one_or_none()
    if not lms_conn:
        lms_conn = LMSConnection(
            user_id=current_user.id,
            lms_type="manual",
            base_url="https://manual.coursework.local",
            encrypted_token=encrypt_secret("manual-local-token"),
            sync_interval_minutes=60,
            is_active=True,
        )
        db.add(lms_conn)
        await db.flush()

    # 2. Ensure course exists under this connection
    crs_stmt = select(Course).where(
        Course.lms_connection_id == lms_conn.id,
        Course.course_name == assignment_in.course_name,
    )
    crs_res = await db.execute(crs_stmt)
    course = crs_res.scalar_one_or_none()
    if not course:
        course = Course(
            lms_connection_id=lms_conn.id,
            external_course_id=f"CRS-{generate_uuid()[:8]}",
            course_name=assignment_in.course_name,
            course_code=assignment_in.course_code or "CRS-AUTO",
            is_monitored=True,
        )
        db.add(course)
        await db.flush()

    # 3. Create the assignment
    new_assign = Assignment(
        course_id=course.id,
        external_assignment_id=f"MANUAL-{generate_uuid()[:8]}",
        title=assignment_in.title.strip(),
        description_text=assignment_in.description_text.strip(),
        description_html=f"<p>{assignment_in.description_text.strip()}</p>",
        deadline=assignment_in.deadline,
        status="DETECTED",
        task_specification={},
    )
    db.add(new_assign)
    await db.commit()
    await db.refresh(new_assign)

    return AssignmentDetailResponse(
        id=new_assign.id,
        course_id=course.id,
        course_name=course.course_name,
        course_code=course.course_code,
        external_assignment_id=new_assign.external_assignment_id,
        title=new_assign.title,
        description_html=new_assign.description_html,
        description_text=new_assign.description_text,
        deadline=new_assign.deadline,
        status=new_assign.status,
        category=new_assign.category,
        task_specification=new_assign.task_specification,
        needs_clarification_prompt=None,
        student_clarification_response=None,
        files=[],
        created_at=new_assign.created_at,
        updated_at=new_assign.updated_at,
    )


@router.post("/{assignment_id}/attachments", response_model=AssignmentFileResponse)
async def upload_assignment_attachment(
    assignment_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a supplementary assignment brief or lab sheet (PDF, Word, or code file)."""
    query = (
        select(Assignment)
        .where(Assignment.id == assignment_id)
        .options(selectinload(Assignment.course), selectinload(Assignment.files))
    )
    res = await db.execute(query)
    assignment = res.scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")

    assign_dir = os.path.join(settings.UPLOAD_DIR, str(assignment.id))
    os.makedirs(assign_dir, exist_ok=True)
    dest_filename = os.path.basename(file.filename or "attachment")
    dest_path = os.path.join(assign_dir, dest_filename)

    hasher = hashlib.sha256()
    size = 0
    with open(dest_path, "wb") as f_out:
        while chunk := await file.read(65536):
            hasher.update(chunk)
            f_out.write(chunk)
            size += len(chunk)

    checksum = hasher.hexdigest()
    extracted_text = ""
    try:
        from app.services.sandbox.parsers import DocumentParser
        extracted_text = DocumentParser.extract_text(dest_path)
    except Exception as e:
        logger.warning(f"Failed to extract text from {dest_filename}: {e}")

    db_file = AssignmentFile(
        assignment_id=assignment.id,
        filename=dest_filename,
        file_path=dest_path,
        file_size_bytes=size,
        mime_type=file.content_type,
        sha256_checksum=checksum,
        extracted_text=extracted_text,
    )
    db.add(db_file)

    # If assignment had no files or was blocked waiting for brief, reset to DOWNLOADED
    if assignment.status in ["DETECTED", "NEEDS_STUDENT_INPUT"]:
        assignment.status = "DOWNLOADED"
        assignment.needs_clarification_prompt = None

    await db.commit()
    await db.refresh(db_file)
    return db_file
