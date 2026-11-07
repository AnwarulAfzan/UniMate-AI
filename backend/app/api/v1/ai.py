from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_superuser, get_current_user, get_db
from app.models.ai import AIProviderConfiguration
from app.models.user import User
from app.schemas.ai import (
    AIProviderConfigCreate,
    AIProviderConfigResponse,
    AITestRequest,
    AITestResponse,
    AIUsageMetricsResponse,
)
from app.services.ai.base import AIGenerationOptions, AIMessage, TaskType
from app.services.ai.manager import AIModelManager
from app.services.ai.tracker import AIUsageTracker
from app.services.auth_service import encrypt_secret

router = APIRouter(prefix="/ai", tags=["AI Provider Abstraction"])


def map_config_to_response(cfg: AIProviderConfiguration) -> AIProviderConfigResponse:
    return AIProviderConfigResponse(
        id=cfg.id,
        provider_name=cfg.provider_name,
        model_name=cfg.model_name,
        is_active=cfg.is_active,
        is_default=cfg.is_default,
        api_base_url=cfg.api_base_url,
        max_tokens=cfg.max_tokens,
        temperature=cfg.temperature,
        cost_per_1k_input_tokens=cfg.cost_per_1k_input_tokens,
        cost_per_1k_output_tokens=cfg.cost_per_1k_output_tokens,
        has_api_key=bool(cfg.encrypted_api_key),
        created_at=cfg.created_at,
        updated_at=cfg.updated_at,
    )


@router.get("/providers", response_model=List[AIProviderConfigResponse])
async def list_providers(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all configured AI providers and models."""
    stmt = select(AIProviderConfiguration).order_by(
        AIProviderConfiguration.is_default.desc(),
        AIProviderConfiguration.created_at.asc(),
    )
    res = await db.execute(stmt)
    configs = res.scalars().all()
    return [map_config_to_response(c) for c in configs]


@router.post("/providers", response_model=AIProviderConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_or_update_provider(
    config_in: AIProviderConfigCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add or update an AI provider configuration. Encrypts the secret API key at rest."""
    # If set as default, remove default flag from others
    if config_in.is_default:
        existing_defaults = await db.execute(
            select(AIProviderConfiguration).where(AIProviderConfiguration.is_default == True)
        )
        for d in existing_defaults.scalars().all():
            d.is_default = False

    encrypted_key = encrypt_secret(config_in.api_key) if config_in.api_key else None

    # Check if a configuration with this provider & model already exists
    existing = await db.execute(
        select(AIProviderConfiguration).where(
            AIProviderConfiguration.provider_name == config_in.provider_name.lower(),
            AIProviderConfiguration.model_name == config_in.model_name,
        )
    )
    target_cfg = existing.scalar_one_or_none()

    if target_cfg:
        target_cfg.is_active = True
        target_cfg.is_default = config_in.is_default
        if config_in.api_key:
            target_cfg.encrypted_api_key = encrypted_key
        target_cfg.api_base_url = config_in.api_base_url
        target_cfg.max_tokens = config_in.max_tokens
        target_cfg.temperature = config_in.temperature
        target_cfg.cost_per_1k_input_tokens = config_in.cost_per_1k_input_tokens
        target_cfg.cost_per_1k_output_tokens = config_in.cost_per_1k_output_tokens
        await db.commit()
        await db.refresh(target_cfg)
        return map_config_to_response(target_cfg)

    new_cfg = AIProviderConfiguration(
        provider_name=config_in.provider_name.lower(),
        model_name=config_in.model_name,
        is_active=True,
        is_default=config_in.is_default,
        encrypted_api_key=encrypted_key,
        api_base_url=config_in.api_base_url,
        max_tokens=config_in.max_tokens,
        temperature=config_in.temperature,
        cost_per_1k_input_tokens=config_in.cost_per_1k_input_tokens,
        cost_per_1k_output_tokens=config_in.cost_per_1k_output_tokens,
    )
    db.add(new_cfg)
    await db.commit()
    await db.refresh(new_cfg)
    return map_config_to_response(new_cfg)


@router.patch("/providers/{config_id}/set-default", response_model=AIProviderConfigResponse)
async def set_default_provider(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Designate an active provider as the global primary model."""
    stmt = select(AIProviderConfiguration).where(AIProviderConfiguration.id == config_id)
    res = await db.execute(stmt)
    target = res.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider configuration not found.")

    all_res = await db.execute(select(AIProviderConfiguration))
    for c in all_res.scalars().all():
        c.is_default = (c.id == target.id)

    await db.commit()
    await db.refresh(target)
    return map_config_to_response(target)


@router.delete("/providers/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an AI provider configuration."""
    stmt = select(AIProviderConfiguration).where(AIProviderConfiguration.id == config_id)
    res = await db.execute(stmt)
    target = res.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider configuration not found.")

    await db.delete(target)
    await db.commit()
    return None


@router.post("/providers/{config_id}/test", response_model=AITestResponse)
async def test_provider_connection(
    config_id: str,
    test_in: AITestRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Execute a live probe prompt through the specified AI provider configuration."""
    stmt = select(AIProviderConfiguration).where(AIProviderConfiguration.id == config_id)
    res = await db.execute(stmt)
    config = res.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider configuration not found.")

    manager = AIModelManager(db)
    adapter = manager.create_adapter_from_config(config)

    messages = [
        AIMessage(role="system", content="You are UniMate AI testing assistant. Answer concisely in one sentence."),
        AIMessage(role="user", content=test_in.prompt),
    ]
    options = AIGenerationOptions(temperature=test_in.temperature, max_tokens=150)

    try:
        response = await adapter.generate_text(messages, options)
        return AITestResponse(
            success=True,
            content=response.content,
            model_name=response.model_name,
            provider_name=response.provider_name,
            latency_ms=response.latency_ms,
            tokens_used=response.usage.total_tokens,
            estimated_cost_usd=float(response.usage.estimated_cost_usd),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Provider test failed: {str(e)}",
        )


@router.get("/usage", response_model=AIUsageMetricsResponse)
async def get_ai_usage_metrics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve cumulative AI token usage, request counts, and cost tracking."""
    metrics = await AIUsageTracker.get_summary_metrics(db)
    return AIUsageMetricsResponse(**metrics)


@router.get("/usage/assignment/{assignment_id}")
async def get_assignment_ai_usage(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve AI run metrics and cost breakdown for a specific assignment."""
    return await AIUsageTracker.get_assignment_cost_summary(db, assignment_id)
