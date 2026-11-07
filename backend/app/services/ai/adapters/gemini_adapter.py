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


class GeminiAdapter(BaseAIProvider):
    """Adapter for Google Gemini models (Gemini 1.5 Pro, Gemini 1.5 Flash, Gemini 2.0)."""

    def __init__(
        self,
        model_name: str = "gemini-3.5-flash",
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = "https://generativelanguage.googleapis.com/v1beta",
        cost_per_1k_input: Decimal = Decimal("0.000075"),
        cost_per_1k_output: Decimal = Decimal("0.000300"),
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        super().__init__(
            model_name=model_name,
            api_key=api_key,
            api_base_url=api_base_url or "https://generativelanguage.googleapis.com/v1beta",
            cost_per_1k_input=cost_per_1k_input,
            cost_per_1k_output=cost_per_1k_output,
        )
        self._transport = transport

    @property
    def provider_type(self) -> AIProviderType:
        return AIProviderType.GEMINI

    def _get_client(self, timeout: float) -> httpx.AsyncClient:
        headers = {
            "x-goog-api-key": self.api_key or "",
            "Content-Type": "application/json",
        }
        return httpx.AsyncClient(headers=headers, timeout=timeout, transport=self._transport)

    async def generate_text(
        self,
        messages: List[AIMessage],
        options: Optional[AIGenerationOptions] = None,
    ) -> AIResponse:
        opts = options or AIGenerationOptions()
        url = f"{self.api_base_url.rstrip('/')}/models/{self.model_name}:generateContent"

        # Convert messages to Gemini contents structure
        contents: List[Dict[str, Any]] = []
        for m in messages:
            role = "user" if m.role in ["user", "system"] else "model"
            contents.append({
                "role": role,
                "parts": [{"text": m.content}],
            })

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": opts.temperature,
                "maxOutputTokens": opts.max_tokens,
            },
        }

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
                            error_msg = f"Gemini {resp.status_code}: {err_obj['message']}"
                except Exception:
                    error_msg = f"Gemini {resp.status_code}: {resp.text}"
                raise ValueError(error_msg)
            data = resp.json()

        latency_ms = int((time.perf_counter() - start_time) * 1000)

        candidates = data.get("candidates", [])
        text_content = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            for p in parts:
                text_content += p.get("text", "")

        usage_meta = data.get("usageMetadata", {})
        prompt_tokens = usage_meta.get("promptTokenCount", self.count_tokens(" ".join([m.content for m in messages])))
        completion_tokens = usage_meta.get("candidatesTokenCount", self.count_tokens(text_content))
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
        instruction = (
            f"You MUST output valid, parseable JSON conforming strictly to:\n{schema_json}\n"
            "Output ONLY the JSON object. No Markdown code fences."
        )
        enhanced_messages = [AIMessage(role="user", content=instruction)] + messages
        response = await self.generate_text(enhanced_messages, options)
        cleaned = response.content.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        parsed = json.loads(cleaned.strip())
        return response_schema.model_validate(parsed)
