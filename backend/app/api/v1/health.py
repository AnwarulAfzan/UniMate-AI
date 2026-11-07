from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db
from app.config import settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["Health & System"])


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)):
    """Health check endpoint that verifies API and database responsiveness."""
    try:
        # Check database connectivity
        result = await db.execute(text("SELECT 1"))
        result.scalar_one()
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connectivity check failed: {db_status}"
        )

    return HealthResponse(
        status="healthy",
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        database=db_status,
        timestamp=datetime.now(timezone.utc).isoformat()
    )


@router.get("/system/info")
async def system_info():
    """Returns application metadata, configuration status, and enabled features."""
    return {
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "features": {
            "moodle_integration": "ready",
            "multi_agent_pipeline": "ready",
            "independent_qa": "enforced",
            "human_in_the_loop_approval": "mandatory",
            "sandboxed_execution": "ready"
        },
        "supported_disciplines": [
            "Engineering",
            "Computer Science & IT",
            "Business Management",
            "Mathematics",
            "Natural Sciences",
            "Humanities & Social Sciences"
        ]
    }
