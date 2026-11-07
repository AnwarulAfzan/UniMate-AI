from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.api.deps import get_current_user, get_db
from app.models.assignment import Assignment
from app.models.course import Course
from app.models.lms import LMSConnection
from app.models.user import User
from app.schemas.assignment import AssignmentDetailResponse, AssignmentResponse

router = APIRouter(prefix="/assignments", tags=["Assignments"])


@router.get("/", response_model=List[AssignmentResponse])
async def list_assignments(
    status_filter: Optional[str] = Query(None, alias="status"),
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
        .order_by(Assignment.deadline.asc().nulls_last())
    )
    if status_filter:
        query = query.where(Assignment.status == status_filter)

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
