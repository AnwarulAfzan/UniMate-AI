from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.api.deps import get_current_user, get_db
from app.models.assignment import Assignment
from app.models.course import Course
from app.models.lms import LMSConnection
from app.models.user import User
from app.schemas.assignment import AssignmentResponse
from app.schemas.dashboard import DashboardStatsResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve summarized assignment analytics and recent activity for the logged-in student."""
    # Check LMS connection
    lms_stmt = select(LMSConnection).where(
        LMSConnection.user_id == current_user.id,
        LMSConnection.is_active == True
    )
    lms_res = await db.execute(lms_stmt)
    lms_connections = lms_res.scalars().all()
    lms_connected = len(lms_connections) > 0
    lms_ids = [lms.id for lms in lms_connections]

    # Active courses
    courses_count = 0
    course_ids = []
    if lms_ids:
        courses_stmt = select(Course).where(
            Course.lms_connection_id.in_(lms_ids),
            Course.is_monitored == True
        )
        courses_res = await db.execute(courses_stmt)
        courses = courses_res.scalars().all()
        courses_count = len(courses)
        course_ids = [c.id for c in courses]

    if not course_ids:
        return DashboardStatsResponse(
            total_assignments=0,
            new_assignments=0,
            in_progress_assignments=0,
            ready_for_approval=0,
            submitted_assignments=0,
            failed_assignments=0,
            active_courses_count=courses_count,
            lms_connected=lms_connected,
            recent_assignments=[],
        )

    # Query assignments for these courses
    assignments_stmt = (
        select(Assignment)
        .where(Assignment.course_id.in_(course_ids))
        .options(selectinload(Assignment.course))
        .order_by(Assignment.created_at.desc())
    )
    assignments_res = await db.execute(assignments_stmt)
    assignments = assignments_res.scalars().all()

    total = len(assignments)
    new_count = sum(1 for a in assignments if a.status in ["DETECTED", "DOWNLOADED"])
    in_progress = sum(1 for a in assignments if a.status in ["ANALYZING", "GENERATING", "TESTING", "REVIEWING", "CORRECTING"])
    ready = sum(1 for a in assignments if a.status == "READY_FOR_APPROVAL")
    submitted = sum(1 for a in assignments if a.status == "SUBMITTED")
    failed = sum(1 for a in assignments if a.status == "FAILED")

    now = datetime.now(timezone.utc)
    # Prioritize upcoming active assignments first on the dashboard
    upcoming_assignments = [a for a in assignments if a.deadline is None or a.deadline >= now]
    dashboard_display_list = sorted(
        upcoming_assignments if upcoming_assignments else assignments,
        key=lambda a: (0 if a.deadline and a.deadline >= now else 1, a.deadline if a.deadline else a.created_at)
    )

    recent_pydantic: list[AssignmentResponse] = []
    for a in dashboard_display_list[:5]:
        item = AssignmentResponse(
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
        recent_pydantic.append(item)

    return DashboardStatsResponse(
        total_assignments=total,
        new_assignments=new_count,
        in_progress_assignments=in_progress,
        ready_for_approval=ready,
        submitted_assignments=submitted,
        failed_assignments=failed,
        active_courses_count=courses_count,
        lms_connected=lms_connected,
        recent_assignments=recent_pydantic,
    )
