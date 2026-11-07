import asyncio
import logging
from typing import Any, Dict
from app.database import AsyncSessionLocal
from app.services.agents.orchestrator import GenerationOrchestrator
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


async def _async_analyze_assignment(assignment_id: str) -> Dict[str, Any]:
    async with AsyncSessionLocal() as session:
        orchestrator = GenerationOrchestrator(db=session)
        return await orchestrator.analyze_assignment(assignment_id)


async def _async_generate_assignment(assignment_id: str) -> Dict[str, Any]:
    async with AsyncSessionLocal() as session:
        orchestrator = GenerationOrchestrator(db=session)
        return await orchestrator.generate_assignment(assignment_id)


async def _async_clarify_assignment(assignment_id: str, clarification: str) -> Dict[str, Any]:
    async with AsyncSessionLocal() as session:
        orchestrator = GenerationOrchestrator(db=session)
        return await orchestrator.clarify_assignment(assignment_id, clarification)


@celery_app.task(name="app.workers.workflow_tasks.analyze_assignment_task")
def analyze_assignment_task(assignment_id: str) -> Dict[str, Any]:
    """Background task to run requirement extraction and rubric analysis."""
    try:
        logger.info(f"Starting background requirement analysis for assignment {assignment_id}")
        return asyncio.run(_async_analyze_assignment(assignment_id))
    except Exception as e:
        logger.error(f"Analysis task failed for assignment {assignment_id}: {str(e)}")
        raise


@celery_app.task(name="app.workers.workflow_tasks.generate_assignment_task")
def generate_assignment_task(assignment_id: str) -> Dict[str, Any]:
    """Background task to run autonomous specialized multi-agent generation."""
    try:
        logger.info(f"Starting background multi-agent generation for assignment {assignment_id}")
        return asyncio.run(_async_generate_assignment(assignment_id))
    except Exception as e:
        logger.error(f"Generation task failed for assignment {assignment_id}: {str(e)}")
        raise


@celery_app.task(name="app.workers.workflow_tasks.clarify_assignment_task")
def clarify_assignment_task(assignment_id: str, clarification: str) -> Dict[str, Any]:
    """Background task to apply student clarification and re-analyze."""
    try:
        logger.info(f"Processing student clarification for assignment {assignment_id}")
        return asyncio.run(_async_clarify_assignment(assignment_id, clarification))
    except Exception as e:
        logger.error(f"Clarification task failed for assignment {assignment_id}: {str(e)}")
        raise
