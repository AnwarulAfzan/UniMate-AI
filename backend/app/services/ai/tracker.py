from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.ai import AIRun
from app.models.job import ProcessingJob
from app.services.ai.base import AIResponse


class AIUsageTracker:
    """Tracks token consumption, latency, and estimated dollar costs across all agent executions."""

    @staticmethod
    async def record_run(
        db: AsyncSession,
        agent_name: str,
        response: Optional[AIResponse] = None,
        job_id: Optional[str] = None,
        provider_config_id: Optional[str] = None,
        error_message: Optional[str] = None,
        latency_ms: int = 0,
    ) -> AIRun:
        """Persist an AI execution record into ai_runs."""
        prompt_tokens = response.usage.prompt_tokens if response else 0
        completion_tokens = response.usage.completion_tokens if response else 0
        estimated_cost = response.usage.estimated_cost_usd if response else Decimal("0.000000")
        actual_latency = response.latency_ms if response else latency_ms
        status = "FAILED" if error_message else "SUCCESS"

        run_entry = AIRun(
            job_id=job_id,
            provider_config_id=provider_config_id,
            agent_name=agent_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_usd=estimated_cost,
            latency_ms=actual_latency,
            status=status,
            error_message=error_message,
        )
        db.add(run_entry)
        await db.commit()
        await db.refresh(run_entry)
        return run_entry

    @staticmethod
    async def get_summary_metrics(db: AsyncSession) -> Dict[str, Any]:
        """Aggregate total tokens, costs, and run counts."""
        stmt = select(
            func.count(AIRun.id).label("total_runs"),
            func.coalesce(func.sum(AIRun.prompt_tokens), 0).label("total_prompt_tokens"),
            func.coalesce(func.sum(AIRun.completion_tokens), 0).label("total_completion_tokens"),
            func.coalesce(func.sum(AIRun.estimated_cost_usd), Decimal("0.00")).label("total_cost_usd"),
            func.coalesce(func.avg(AIRun.latency_ms), 0).label("avg_latency_ms"),
        )
        res = await db.execute(stmt)
        row = res.one()

        return {
            "total_runs": int(row.total_runs),
            "total_prompt_tokens": int(row.total_prompt_tokens),
            "total_completion_tokens": int(row.total_completion_tokens),
            "total_tokens": int(row.total_prompt_tokens) + int(row.total_completion_tokens),
            "total_cost_usd": float(row.total_cost_usd),
            "avg_latency_ms": int(row.avg_latency_ms),
        }

    @staticmethod
    async def get_assignment_cost_summary(db: AsyncSession, assignment_id: str) -> Dict[str, Any]:
        """Retrieve total AI usage and cost breakdown for a specific assignment."""
        # Find all processing jobs associated with this assignment
        jobs_stmt = select(ProcessingJob.id).where(ProcessingJob.assignment_id == assignment_id)
        jobs_res = await db.execute(jobs_stmt)
        job_ids = jobs_res.scalars().all()

        if not job_ids:
            return {
                "assignment_id": assignment_id,
                "total_runs": 0,
                "total_tokens": 0,
                "total_cost_usd": 0.0,
                "agent_breakdown": {},
            }

        runs_stmt = select(AIRun).where(AIRun.job_id.in_(job_ids))
        runs_res = await db.execute(runs_stmt)
        runs = runs_res.scalars().all()

        total_tokens = sum(r.prompt_tokens + r.completion_tokens for r in runs)
        total_cost = sum(r.estimated_cost_usd for r in runs)

        agent_breakdown: Dict[str, Dict[str, Any]] = {}
        for r in runs:
            if r.agent_name not in agent_breakdown:
                agent_breakdown[r.agent_name] = {"runs": 0, "tokens": 0, "cost_usd": Decimal("0.00")}
            agent_breakdown[r.agent_name]["runs"] += 1
            agent_breakdown[r.agent_name]["tokens"] += (r.prompt_tokens + r.completion_tokens)
            agent_breakdown[r.agent_name]["cost_usd"] += r.estimated_cost_usd

        # Convert Decimals to float for JSON
        serializable_breakdown = {
            k: {
                "runs": v["runs"],
                "tokens": v["tokens"],
                "cost_usd": float(v["cost_usd"]),
            }
            for k, v in agent_breakdown.items()
        }

        return {
            "assignment_id": assignment_id,
            "total_runs": len(runs),
            "total_tokens": total_tokens,
            "total_cost_usd": float(total_cost),
            "agent_breakdown": serializable_breakdown,
        }
