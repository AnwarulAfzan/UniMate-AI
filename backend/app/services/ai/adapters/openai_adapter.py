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


class OpenAIAdapter(BaseAIProvider):
    """Adapter for OpenAI API and compatible interfaces (Azure, OpenRouter, Groq, DeepSeek)."""

    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = "https://api.openai.com/v1",
        cost_per_1k_input: Decimal = Decimal("0.000150"),
        cost_per_1k_output: Decimal = Decimal("0.000600"),
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(
            model_name=model_name,
            api_key=api_key,
            api_base_url=api_base_url or "https://api.openai.com/v1",
            cost_per_1k_input=cost_per_1k_input,
            cost_per_1k_output=cost_per_1k_output,
        )
        self._transport = transport

    @property
    def provider_type(self) -> AIProviderType:
        return AIProviderType.OPENAI

    def _get_client(self, timeout: float) -> httpx.AsyncClient:
        headers = {
            "Authorization": f"Bearer {self.api_key or ''}",
            "Content-Type": "application/json",
        }
        return httpx.AsyncClient(headers=headers, timeout=timeout, transport=self._transport)

    async def generate_text(
        self,
        messages: List[AIMessage],
        options: Optional[AIGenerationOptions] = None,
    ) -> AIResponse:
        opts = options or AIGenerationOptions()
        url = f"{self.api_base_url.rstrip('/')}/chat/completions"

        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": opts.temperature,
            "max_tokens": opts.max_tokens,
        }
        if opts.top_p is not None:
            payload["top_p"] = opts.top_p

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
                            error_msg = f"OpenAI {resp.status_code}: {err_obj['message']}"
                        elif isinstance(err_obj, str):
                            error_msg = f"OpenAI {resp.status_code}: {err_obj}"
                except Exception:
                    error_msg = f"OpenAI {resp.status_code}: {resp.text}"
                if resp.status_code == 429:
                    error_msg += " (Tip: OpenAI 429 means your API credit balance is $0.00 on platform.openai.com/billing. ChatGPT Plus does not cover API credits.)"
                raise ValueError(error_msg)
            data = resp.json()

        latency_ms = int((time.perf_counter() - start_time) * 1000)

        choices = data.get("choices", [])
        content = choices[0].get("message", {}).get("content", "") if choices else ""
        raw_usage = data.get("usage", {})
        prompt_tokens = raw_usage.get("prompt_tokens", self.count_tokens(" ".join([m.content for m in messages])))
        completion_tokens = raw_usage.get("completion_tokens", self.count_tokens(content))
        cost = self.estimate_cost(prompt_tokens, completion_tokens)

        return AIResponse(
            content=content,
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
        system_instruction = (
            f"You MUST output raw, valid JSON conforming exactly to the following JSON schema:\n{schema_json}\n"
            "Do NOT wrap with markdown ticks like ```json. Output ONLY raw JSON."
        )

        enhanced_messages = [AIMessage(role="system", content=system_instruction)] + messages
        opts = options or AIGenerationOptions()

        url = f"{self.api_base_url.rstrip('/')}/chat/completions"
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in enhanced_messages],
            "temperature": opts.temperature,
            "max_tokens": opts.max_tokens,
            "response_format": {"type": "json_object"},
        }

        async with self._get_client(opts.timeout_seconds) as client:
            resp = await client.post(url, json=payload)
            if resp.is_error:
                error_msg = f"HTTP {resp.status_code}"
                try:
                    err_json = resp.json()
                    if isinstance(err_json, dict) and "error" in err_json:
                        err_obj = err_json["error"]
                        if isinstance(err_obj, dict) and "message" in err_obj:
                            error_msg = f"OpenAI {resp.status_code}: {err_obj['message']}"
                        elif isinstance(err_obj, str):
                            error_msg = f"OpenAI {resp.status_code}: {err_obj}"
                except Exception:
                    error_msg = f"OpenAI {resp.status_code}: {resp.text}"
                if resp.status_code == 429:
                    error_msg += " (Tip: OpenAI 429 means your API credit balance is $0.00 on platform.openai.com/billing. ChatGPT Plus does not cover API credits.)"
                raise ValueError(error_msg)
            data = resp.json()

        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return response_schema.model_validate(parsed)
