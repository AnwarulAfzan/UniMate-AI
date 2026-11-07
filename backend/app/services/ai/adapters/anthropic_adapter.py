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


class AnthropicAdapter(BaseAIProvider):
    """Adapter for Anthropic Claude models (Claude 3.5 Sonnet, Claude 3.5 Haiku, Claude 3 Opus)."""

    def __init__(
        self,
        model_name: str = "claude-3-5-sonnet-20241022",
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = "https://api.anthropic.com/v1",
        cost_per_1k_input: Decimal = Decimal("0.003000"),
        cost_per_1k_output: Decimal = Decimal("0.015000"),
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(
            model_name=model_name,
            api_key=api_key,
            api_base_url=api_base_url or "https://api.anthropic.com/v1",
            cost_per_1k_input=cost_per_1k_input,
            cost_per_1k_output=cost_per_1k_output,
        )
        self._transport = transport

    @property
    def provider_type(self) -> AIProviderType:
        return AIProviderType.ANTHROPIC

    def _get_client(self, timeout: float) -> httpx.AsyncClient:
        headers = {
            "x-api-key": self.api_key or "",
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        return httpx.AsyncClient(headers=headers, timeout=timeout, transport=self._transport)

    async def generate_text(
        self,
        messages: List[AIMessage],
        options: Optional[AIGenerationOptions] = None,
    ) -> AIResponse:
        opts = options or AIGenerationOptions()
        url = f"{self.api_base_url.rstrip('/')}/messages"

        # Anthropic separates system prompt from conversational turns
        system_prompts: List[str] = []
        user_turns: List[Dict[str, str]] = []

        for m in messages:
            if m.role == "system":
                system_prompts.append(m.content)
            else:
                user_turns.append({"role": m.role, "content": m.content})

        if not user_turns:
            user_turns.append({"role": "user", "content": "Begin task."})

        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": user_turns,
            "max_tokens": opts.max_tokens,
            "temperature": opts.temperature,
        }
        if system_prompts:
            payload["system"] = "\n\n".join(system_prompts)

        start_time = time.perf_counter()
        async with self._get_client(opts.timeout_seconds) as client:
            resp = await client.post(url, json=payload)
            if resp.is_error:
                error_msg = f"HTTP {resp.status_code}"
                try:
                    err_json = resp.json()
                    if isinstance(err_json, dict) and "error" in err_json:
                        err_obj = err_json["error"]
                        if isinstance(err_obj, dict) and "message" in err_obj:
                            error_msg = f"Anthropic {resp.status_code}: {err_obj['message']}"
                except Exception:
                    error_msg = f"Anthropic {resp.status_code}: {resp.text}"
                raise ValueError(error_msg)
            data = resp.json()

        latency_ms = int((time.perf_counter() - start_time) * 1000)

        raw_content = data.get("content", [])
        text_content = ""
        for block in raw_content:
            if block.get("type") == "text":
                text_content += block.get("text", "")

        raw_usage = data.get("usage", {})
        prompt_tokens = raw_usage.get("input_tokens", self.count_tokens(" ".join([m.content for m in messages])))
        completion_tokens = raw_usage.get("output_tokens", self.count_tokens(text_content))
        cost = self.estimate_cost(prompt_tokens, completion_tokens)

        return AIResponse(
            content=text_content,
            model_name=self.model_name,
            provider_name=self.provider_type.value,
            usage=AITokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                estimated_cost_usd=cost,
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
        schema_instruction = (
            f"You are a structured data extractor. You must respond ONLY with raw, valid JSON conforming to:\n"
            f"{schema_json}\n"
            "Do NOT include markdown formatting or explanations."
        )

        enhanced_messages = [AIMessage(role="system", content=schema_instruction)] + messages
        response = await self.generate_text(enhanced_messages, options)
        cleaned = response.content.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        parsed = json.loads(cleaned.strip())
        return response_schema.model_validate(parsed)
