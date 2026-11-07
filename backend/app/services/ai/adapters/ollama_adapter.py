import json
import time
from decimal import Decimal
from typing import Any, Dict, List, Optional, Type, TypeVar
import httpx
from pydantic import BaseModel
from app.services.ai.base import (
    AIGenerationOptions,
    AIMessage,
    AIProviderType,
    AIResponse,
    AITokenUsage,
    BaseAIProvider,
)

T = TypeVar("T", bound=BaseModel)


class OllamaAdapter(BaseAIProvider):
    """Adapter for local Ollama instances (Llama 3, Mistral, Qwen, DeepSeek-R1)."""

    def __init__(
        self,
        model_name: str = "llama3.2:latest",
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = "http://localhost:11434",
        cost_per_1k_input: Decimal = Decimal("0.000000"),
        cost_per_1k_output: Decimal = Decimal("0.000000"),
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(
            model_name=model_name,
            api_key=api_key,
            api_base_url=api_base_url or "http://localhost:11434",
            cost_per_1k_input=Decimal("0.000000"),
            cost_per_1k_output=Decimal("0.000000"),
        )
        self._transport = transport

    @property
    def provider_type(self) -> AIProviderType:
        return AIProviderType.OLLAMA

    def _get_client(self, timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=timeout, transport=self._transport)

    async def generate_text(
        self,
        messages: List[AIMessage],
        options: Optional[AIGenerationOptions] = None,
    ) -> AIResponse:
        opts = options or AIGenerationOptions()
        url = f"{self.api_base_url.rstrip('/')}/api/chat"

        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {
                "temperature": opts.temperature,
            },
        }

        start_time = time.perf_counter()
        async with self._get_client(opts.timeout_seconds) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        latency_ms = int((time.perf_counter() - start_time) * 1000)

        content = data.get("message", {}).get("content", "")
        prompt_tokens = data.get("prompt_eval_count", self.count_tokens(" ".join([m.content for m in messages])))
        completion_tokens = data.get("eval_count", self.count_tokens(content))

        return AIResponse(
            content=content,
            model_name=self.model_name,
            provider_name=self.provider_type.value,
            usage=AITokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                estimated_cost_usd=Decimal("0.000000"),
            ),
            latency_ms=latency_ms,
        )

    async def generate_structured(
        self,
        messages: List[AIMessage],
        response_schema: Type[T],
        options: Optional[AIGenerationOptions] = None,
    ) -> T:
        schema_json = json.dumps(response_schema.model_json_schema(), indent=2)
        instruction = (
            f"You MUST output raw, parseable JSON conforming to this schema:\n{schema_json}\n"
            "Output ONLY the JSON object."
        )
        enhanced_messages = [AIMessage(role="system", content=instruction)] + messages
        opts = options or AIGenerationOptions()
        url = f"{self.api_base_url.rstrip('/')}/api/chat"

        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in enhanced_messages],
            "stream": False,
            "format": "json",
            "options": {
                "temperature": opts.temperature,
            },
        }

        async with self._get_client(opts.timeout_seconds) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        content = data.get("message", {}).get("content", "")
        parsed = json.loads(content)
        return response_schema.model_validate(parsed)
