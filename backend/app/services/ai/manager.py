import logging
import time
from decimal import Decimal
from typing import Any, Dict, List, Optional, Type, TypeVar
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai import AIProviderConfiguration
from app.services.ai.adapters import (
    AnthropicAdapter,
    GeminiAdapter,
    MockAIProvider,
    OllamaAdapter,
    OpenAIAdapter,
)
from app.services.ai.base import (
    AIGenerationOptions,
    AIMessage,
    AIProviderType,
    AIResponse,
    BaseAIProvider,
    TaskType,
)
from app.services.ai.tracker import AIUsageTracker
from app.services.auth_service import decrypt_secret

logger = logging.getLogger(__name__)
T = TypeVar("T")


class AIModelManager:
    """Manages AI provider adapters, model routing by task complexity, and automatic failover."""

    _global_override_provider: Optional[BaseAIProvider] = None

    def __init__(self, db: Optional[AsyncSession] = None):
        self.db = db
        self._custom_providers: Dict[str, BaseAIProvider] = {}

    @classmethod
    def set_global_override(cls, provider: Optional[BaseAIProvider]) -> None:
        """Set a global override provider for all AIModelManager instances (ideal for test harnesses)."""
        cls._global_override_provider = provider

    def register_provider(self, name: str, provider: BaseAIProvider) -> None:
        """Register an adapter instance in-memory (useful for testing and overrides)."""
        self._custom_providers[name] = provider

    def create_adapter_from_config(self, config: AIProviderConfiguration) -> BaseAIProvider:
        """Instantiate the appropriate adapter from a database configuration."""
        decrypted_key = decrypt_secret(config.encrypted_api_key) if config.encrypted_api_key else None

        ptype = config.provider_name.lower()
        if ptype == AIProviderType.OPENAI.value:
            return OpenAIAdapter(
                model_name=config.model_name,
                api_key=decrypted_key,
                api_base_url=config.api_base_url,
                cost_per_1k_input=config.cost_per_1k_input_tokens,
                cost_per_1k_output=config.cost_per_1k_output_tokens,
            )
        elif ptype == AIProviderType.ANTHROPIC.value:
            return AnthropicAdapter(
                model_name=config.model_name,
                api_key=decrypted_key,
                api_base_url=config.api_base_url,
                cost_per_1k_input=config.cost_per_1k_input_tokens,
                cost_per_1k_output=config.cost_per_1k_output_tokens,
            )
        elif ptype == AIProviderType.GEMINI.value:
            return GeminiAdapter(
                model_name=config.model_name,
                api_key=decrypted_key,
                api_base_url=config.api_base_url,
                cost_per_1k_input=config.cost_per_1k_input_tokens,
                cost_per_1k_output=config.cost_per_1k_output_tokens,
            )
        elif ptype == AIProviderType.OLLAMA.value:
            return OllamaAdapter(
                model_name=config.model_name,
                api_base_url=config.api_base_url,
            )
        else:
            return MockAIProvider(model_name=config.model_name)

    async def get_providers_for_task(self, task_type: TaskType) -> List[BaseAIProvider]:
        """Return an ordered list of providers for a task (primary first, followed by fallbacks)."""
        if self._global_override_provider:
            return [self._global_override_provider]

        if self._custom_providers:
            return list(self._custom_providers.values())

        if not self.db:
            return [MockAIProvider()]

        # Query active providers from database
        stmt = (
            select(AIProviderConfiguration)
            .where(AIProviderConfiguration.is_active == True)
            .order_by(AIProviderConfiguration.is_default.desc(), AIProviderConfiguration.created_at.asc())
        )
        res = await self.db.execute(stmt)
        configs = res.scalars().all()

        if not configs:
            return [MockAIProvider()]

        return [self.create_adapter_from_config(cfg) for cfg in configs]

    async def execute_text_generation(
        self,
        task_type: TaskType,
        agent_name: str,
        messages: List[AIMessage],
        options: Optional[AIGenerationOptions] = None,
        job_id: Optional[str] = None,
    ) -> AIResponse:
        """Execute text generation with automatic failover across configured providers."""
        providers = await self.get_providers_for_task(task_type)
        last_error: Optional[Exception] = None

        for idx, provider in enumerate(providers):
            start_time = time.perf_counter()
            try:
                logger.info(f"Attempting generation with provider '{provider.provider_type.value}' ({provider.model_name}) for {agent_name}")
                response = await provider.generate_text(messages, options)

                # Track successful execution in database if session available
                if self.db:
                    await AIUsageTracker.record_run(
                        db=self.db,
                        agent_name=agent_name,
                        response=response,
                        job_id=job_id,
                    )

                return response

            except Exception as e:
                latency_ms = int((time.perf_counter() - start_time) * 1000)
                logger.warning(
                    f"Provider '{provider.provider_type.value}' failed during {agent_name}: {str(e)}. "
                    f"Attempting fallback ({idx + 1}/{len(providers)})."
                )
                last_error = e

                if self.db:
                    await AIUsageTracker.record_run(
                        db=self.db,
                        agent_name=agent_name,
                        job_id=job_id,
                        error_message=str(e),
                        latency_ms=latency_ms,
                    )

        # Fallback to MockAIProvider if all configured providers failed
        logger.warning(f"All configured providers failed for '{agent_name}'. Falling back to MockAIProvider.")
        try:
            mock_provider = MockAIProvider()
            return await mock_provider.generate_text(messages, options)
        except Exception:
            raise RuntimeError(
                f"All AI providers failed for agent '{agent_name}'. Last error: {str(last_error)}"
            ) from last_error

    async def execute_structured_generation(
        self,
        task_type: TaskType,
        agent_name: str,
        messages: List[AIMessage],
        response_schema: Type[T],
        options: Optional[AIGenerationOptions] = None,
        job_id: Optional[str] = None,
    ) -> T:
        """Execute structured Pydantic schema generation with automatic failover."""
        providers = await self.get_providers_for_task(task_type)
        last_error: Optional[Exception] = None

        for idx, provider in enumerate(providers):
            start_time = time.perf_counter()
            try:
                logger.info(f"Attempting structured generation with '{provider.provider_type.value}' for {agent_name}")
                structured_res = await provider.generate_structured(messages, response_schema, options)

                if self.db:
                    # Estimate token usage for structured generation
                    prompt_tokens = sum(provider.count_tokens(m.content) for m in messages)
                    completion_tokens = 150  # estimated for structured payload
                    cost = provider.estimate_cost(prompt_tokens, completion_tokens)
                    mock_resp = AIResponse(
                        content="[Structured Output]",
                        model_name=provider.model_name,
                        provider_name=provider.provider_type.value,
                        usage=dict(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens, estimated_cost_usd=cost), # type: ignore
                        latency_ms=int((time.perf_counter() - start_time) * 1000),
                    )
                    await AIUsageTracker.record_run(
                        db=self.db,
                        agent_name=agent_name,
                        response=mock_resp,
                        job_id=job_id,
                    )

                return structured_res

            except Exception as e:
                latency_ms = int((time.perf_counter() - start_time) * 1000)
                logger.warning(f"Structured generation failed with provider '{provider.provider_type.value}': {str(e)}")
                last_error = e

                if self.db:
                    await AIUsageTracker.record_run(
                        db=self.db,
                        agent_name=agent_name,
                        job_id=job_id,
                        error_message=str(e),
                        latency_ms=latency_ms,
                    )

        # Fallback to MockAIProvider if all configured providers failed
        logger.warning(f"All configured providers failed structured generation for '{agent_name}'. Falling back to MockAIProvider.")
        try:
            mock_provider = MockAIProvider()
            return await mock_provider.generate_structured(messages, response_schema, options)
        except Exception:
            raise RuntimeError(
                f"All AI providers failed structured generation for '{agent_name}'. Last error: {str(last_error)}"
            ) from last_error
