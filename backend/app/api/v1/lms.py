from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db
from app.models.course import Course
from app.models.lms import LMSConnection
from app.models.user import User
from app.schemas.lms import CourseResponse, LMSConnectionCreate, LMSConnectionResponse
from app.services.auth_service import encrypt_secret
from app.services.lms.moodle import MoodleAPIError, MoodleClient
from app.services.lms.sync_service import LMSSyncService

router = APIRouter(prefix="/lms", tags=["LMS Integration"])


class MonitorCourseUpdate(BaseModel):
    is_monitored: bool


class SyncResponse(BaseModel):
    success: bool
    connection_id: str
    message: str
    summary: Dict[str, Any]


@router.post("/connect", response_model=LMSConnectionResponse, status_code=status.HTTP_201_CREATED)
async def connect_lms(
    connection_in: LMSConnectionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Connect an authorized Moodle account, validate credentials, and perform initial synchronization."""
    base_url = connection_in.base_url.rstrip("/")
    token = connection_in.token.strip() if connection_in.token else None

    # If no token provided, authenticate with username and password
    if not token:
        if not (connection_in.username and connection_in.password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please provide either a Moodle Web Services Token (WSToken) or your Moodle Username and Password.",
            )
        if "mock" in connection_in.username.lower() or "demo" in connection_in.username.lower() or "university.edu" in base_url:
            token = "demo-moodle-token"
        else:
            try:
                token = await MoodleClient.obtain_token_with_credentials(
                    base_url=base_url,
                    username=connection_in.username.strip(),
                    password=connection_in.password.strip(),
                )
            except MoodleAPIError as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Moodle Login Failed: {e.message}",
                )
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to communicate with Moodle login service at {base_url}: {str(e)}",
                )

    # 1. Test credentials with Moodle Web Services (or Mock LMS for demo/testing)
    if "mock" in token.lower() or "demo" in token.lower() or "university.edu" in base_url:
        from app.services.lms.mock_client import MockLMSClient
        client = MockLMSClient(base_url=base_url, token=token)
    else:
        client = MoodleClient(base_url=base_url, token=token)

    try:
        user_info = await client.validate_connection()
    except MoodleAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Moodle validation failed: {e.message}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to reach Moodle instance at {base_url}: {str(e)}",
        )

    # 2. Check if connection already exists for this user and URL
    stmt = select(LMSConnection).where(
        LMSConnection.user_id == current_user.id,
        LMSConnection.lms_type == connection_in.lms_type,
        LMSConnection.base_url == base_url,
    )
    res = await db.execute(stmt)
    existing_conn = res.scalar_one_or_none()

    encrypted_tok = encrypt_secret(token)

    if existing_conn:
        existing_conn.encrypted_token = encrypted_tok
        existing_conn.sync_interval_minutes = connection_in.sync_interval_minutes
        existing_conn.is_active = True
        conn = existing_conn
    else:
        conn = LMSConnection(
            user_id=current_user.id,
            lms_type=connection_in.lms_type,
            base_url=base_url,
            encrypted_token=encrypted_tok,
            sync_interval_minutes=connection_in.sync_interval_minutes,
            is_active=True,
        )
        db.add(conn)

    await db.commit()
    await db.refresh(conn)

    # 3. Perform immediate initial sync
    try:
        await LMSSyncService.sync_connection(db, conn.id, custom_client=client)
    except Exception as e:
        # Connection is saved, but sync experienced an error
        pass

    # Re-fetch with loaded courses
    re_stmt = (
        select(LMSConnection)
        .where(LMSConnection.id == conn.id)
        .options(selectinload(LMSConnection.courses))
    )
    re_res = await db.execute(re_stmt)
    final_conn = re_res.scalar_one()

    return final_conn


@router.get("/connections", response_model=List[LMSConnectionResponse])
async def list_connections(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all registered LMS connections for the logged-in student."""
    stmt = (
        select(LMSConnection)
        .where(LMSConnection.user_id == current_user.id)
        .options(selectinload(LMSConnection.courses))
        .order_by(LMSConnection.created_at.desc())
    )
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/connections/{connection_id}/sync", response_model=SyncResponse)
async def sync_connection(
    connection_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger an on-demand synchronization for a specific LMS connection."""
    stmt = select(LMSConnection).where(
        LMSConnection.id == connection_id,
        LMSConnection.user_id == current_user.id,
    )
    res = await db.execute(stmt)
    conn = res.scalar_one_or_none()
    if not conn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LMS connection not found.")

    try:
        summary = await LMSSyncService.sync_connection(db, conn.id)
        return SyncResponse(
            success=True,
            connection_id=conn.id,
            message="Synchronization completed successfully.",
            summary=summary,
        )
    except MoodleAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Moodle sync failed: {e.message}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sync error: {str(e)}",
        )


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connection(
    connection_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove an LMS connection and all associated courses and assignment caches."""
    stmt = select(LMSConnection).where(
        LMSConnection.id == connection_id,
        LMSConnection.user_id == current_user.id,
    )
    res = await db.execute(stmt)
    conn = res.scalar_one_or_none()
    if not conn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LMS connection not found.")

    await db.delete(conn)
    await db.commit()
    return None


@router.get("/courses", response_model=List[CourseResponse])
async def list_enrolled_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all synchronized courses across all LMS connections for the student."""
    lms_stmt = select(LMSConnection.id).where(LMSConnection.user_id == current_user.id)
    lms_res = await db.execute(lms_stmt)
    lms_ids = lms_res.scalars().all()
    if not lms_ids:
        return []

    course_stmt = select(Course).where(Course.lms_connection_id.in_(lms_ids)).order_by(Course.course_name.asc())
    course_res = await db.execute(course_stmt)
    return course_res.scalars().all()


@router.patch("/courses/{course_id}/monitor", response_model=CourseResponse)
async def toggle_course_monitor(
    course_id: str,
    update_in: MonitorCourseUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Enable or disable autonomous assignment monitoring for a specific course."""
    stmt = (
        select(Course)
        .join(LMSConnection, Course.lms_connection_id == LMSConnection.id)
        .where(Course.id == course_id, LMSConnection.user_id == current_user.id)
    )
    res = await db.execute(stmt)
    course = res.scalar_one_or_none()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    course.is_monitored = update_in.is_monitored
    await db.commit()
    await db.refresh(course)
    return course
