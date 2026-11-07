import asyncio
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.lms import LMSConnection
from app.services.lms.sync_service import LMSSyncService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


async def _async_sync_connection(connection_id: str):
    async with AsyncSessionLocal() as session:
        return await LMSSyncService.sync_connection(session, connection_id)


async def _async_poll_all_connections():
    now = datetime.now(timezone.utc)
    results = []
    async with AsyncSessionLocal() as session:
        stmt = select(LMSConnection).where(LMSConnection.is_active == True)
        res = await session.execute(stmt)
        active_connections = res.scalars().all()

        for conn in active_connections:
            # Check if sync interval elapsed
            interval = timedelta(minutes=conn.sync_interval_minutes)
            if not conn.last_synced_at or (now - conn.last_synced_at) >= interval:
                try:
                    logger.info(f"Triggering background sync for LMS connection {conn.id} ({conn.base_url})")
                    sync_res = await LMSSyncService.sync_connection(session, conn.id)
                    results.append({"connection_id": conn.id, "status": "success", "summary": sync_res})
                except Exception as e:
                    logger.error(f"Background sync failed for connection {conn.id}: {str(e)}")
                    results.append({"connection_id": conn.id, "status": "failed", "error": str(e)})

    return results


@celery_app.task(name="app.workers.lms_tasks.sync_lms_connection")
def sync_lms_connection(connection_id: str):
    """Celery task to synchronize a single LMS connection on demand."""
    try:
        return asyncio.run(_async_sync_connection(connection_id))
    except Exception as e:
        logger.error(f"Task sync_lms_connection error for {connection_id}: {str(e)}")
        raise


@celery_app.task(name="app.workers.lms_tasks.poll_all_active_lms_connections")
def poll_all_active_lms_connections():
    """Periodic Celery Beat task checking all registered LMS connections."""
    try:
        return asyncio.run(_async_poll_all_connections())
    except Exception as e:
        logger.error(f"Task poll_all_active_lms_connections error: {str(e)}")
        raise
