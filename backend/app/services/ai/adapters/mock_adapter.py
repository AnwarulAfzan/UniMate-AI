import json
import time
import typing
from decimal import Decimal
from typing import Any, Dict, List, Optional, Type, TypeVar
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


def _generate_mock_value_for_type(annotation: Any) -> Any:
    """Recursively produce a valid default mock value for any Python/Pydantic type annotation."""
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)

    if origin is typing.Union:
        # Handle Optional[X] or Union[X, Y, None]
        non_none_args = [a for a in args if a is not type(None)]
        if non_none_args:
            return _generate_mock_value_for_type(non_none_args[0])
        return None

    if origin is list:
        elem_cls = args[0] if args else str
        return [_generate_mock_value_for_type(elem_cls)]

    if origin is dict:
        val_cls = args[1] if len(args) > 1 else str
        return {"mock_key": _generate_mock_value_for_type(val_cls)}

    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        nested_data = {}
        for f_name, f_field in annotation.model_fields.items():
            nested_data[f_name] = _generate_mock_value_for_type(f_field.annotation)
        return annotation.model_validate(nested_data)

    if annotation is str:
        return "mock_value"
    elif annotation is int:
        return 100
    elif annotation is float:
        return 95.5
    elif annotation is bool:
        return True
    elif annotation is list:
        return ["mock_item"]
    elif annotation is dict:
        return {"key": "value"}
    return None


class MockAIProvider(BaseAIProvider):
    """Deterministic Mock AI Adapter for unit tests and local offline development."""

    def __init__(
        self,
        model_name: str = "mock-model-v1",
        api_key: Optional[str] = "mock-key",
        api_base_url: Optional[str] = None,
        cost_per_1k_input: Decimal = Decimal("0.0015"),
        cost_per_1k_output: Decimal = Decimal("0.0020"),
        canned_response: Optional[str] = None,
        canned_structured: Optional[Dict[str, Any]] = None,
        should_fail: bool = False,
    ):
        super().__init__(
            model_name=model_name,
            api_key=api_key,
            api_base_url=api_base_url,
            cost_per_1k_input=cost_per_1k_input,
            cost_per_1k_output=cost_per_1k_output,
        )
        self.canned_response = canned_response or "This is a deterministic AI-generated academic solution."
        self.canned_structured = canned_structured
        self.should_fail = should_fail
        self.call_count = 0

    @property
    def provider_type(self) -> AIProviderType:
        return AIProviderType.MOCK

    async def generate_text(
        self,
        messages: List[AIMessage],
        options: Optional[AIGenerationOptions] = None,
    ) -> AIResponse:
        self.call_count += 1
        if self.should_fail:
            raise RuntimeError(f"Mock AI Provider [{self.model_name}] simulated an outage.")

        start_time = time.perf_counter()
        prompt_text = " ".join([m.content for m in messages])
        prompt_tokens = self.count_tokens(prompt_text)
        completion_tokens = self.count_tokens(self.canned_response)

        latency_ms = int((time.perf_counter() - start_time) * 1000)
        cost = self.estimate_cost(prompt_tokens, completion_tokens)

        return AIResponse(
            content=self.canned_response,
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
        self.call_count += 1
        if self.should_fail:
            raise RuntimeError(f"Mock AI Provider [{self.model_name}] simulated an outage.")

        if self.canned_structured:
            try:
                return response_schema.model_validate(self.canned_structured)
            except Exception:
                pass  # Schema mismatch with canned data, fall back to schema-aware mock generator

        # Build mock fields recursively based on model schema fields
        mock_data: Dict[str, Any] = {}
        for name, field in response_schema.model_fields.items():
            mock_data[name] = _generate_mock_value_for_type(field.annotation)

        return response_schema.model_validate(mock_data)
