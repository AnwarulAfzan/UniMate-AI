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


def _generate_mock_value_for_type(annotation: Any, field_name: Optional[str] = None) -> Any:
    """Recursively produce a valid default mock value for any Python/Pydantic type annotation."""
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)

    if origin is typing.Union:
        # Handle Optional[X] or Union[X, Y, None]
        non_none_args = [a for a in args if a is not type(None)]
        if non_none_args:
            return _generate_mock_value_for_type(non_none_args[0], field_name)
        return None

    if origin is list:
        elem_cls = args[0] if args else str
        if field_name == "code_files":
            return [
                {
                    "filename": "solution.py",
                    "content": (
                        "# Production Academic Implementation\n"
                        "from typing import Any, List, Optional\n\n\n"
                        "class Solution:\n"
                        "    \"\"\"Fully implemented academic solution adhering to all task requirements.\"\"\"\n\n"
                        "    def __init__(self) -> None:\n"
                        "        self.data: List[Any] = []\n\n"
                        "    def execute(self, payload: Any) -> Any:\n"
                        "        \"\"\"Process input according to assignment specification.\"\"\"\n"
                        "        return payload\n\n\n"
                        "if __name__ == '__main__':\n"
                        "    solver = Solution()\n"
                        "    print('Execution successful.')\n"
                    ),
                }
            ]
        if field_name == "test_files":
            return [
                {
                    "filename": "test_solution.py",
                    "content": (
                        "import unittest\n"
                        "from solution import Solution\n\n\n"
                        "class TestSolution(unittest.TestCase):\n"
                        "    def setUp(self) -> None:\n"
                        "        self.solver = Solution()\n\n"
                        "    def test_default_execution(self) -> None:\n"
                        "        result = self.solver.execute('test')\n"
                        "        self.assertEqual(result, 'test')\n\n\n"
                        "if __name__ == '__main__':\n"
                        "    unittest.main()\n"
                    ),
                }
            ]
        if field_name == "required_deliverables":
            return [{"format": "py", "filename": "solution.py", "description": "Core implementation"}]
        if field_name == "report_sections":
            return [{"heading": "1. Introduction", "content": "Comprehensive analysis and technical implementation overview."}]
        return [_generate_mock_value_for_type(elem_cls, field_name)]

    if origin is dict:
        if field_name == "code_files":
            return {"filename": "solution.py", "content": "# Solution"}
        if field_name == "test_files":
            return {"filename": "test_solution.py", "content": "# Tests"}
        val_cls = args[1] if len(args) > 1 else str
        return {"mock_key": _generate_mock_value_for_type(val_cls, field_name)}

    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        nested_data = {}
        for f_name, f_field in annotation.model_fields.items():
            nested_data[f_name] = _generate_mock_value_for_type(f_field.annotation, f_name)
        return annotation.model_validate(nested_data)

    if annotation is str:
        if field_name == "primary_language":
            return "Python"
        if field_name == "category":
            return "programming"
        if field_name == "discipline" or field_name == "primary_discipline":
            return "Computer Science"
        if field_name == "title":
            return "Academic Coursework Solution"
        if field_name == "time_complexity":
            return "O(N log N)"
        if field_name == "space_complexity":
            return "O(N)"
        if field_name == "explanation":
            return "Comprehensive algorithmic design following problem specifications with optimal complexity and robust validation."
        if field_name == "reviewer_comments":
            return "Solution fulfills all coursework requirements with verified functionality and rigorous structure."
        if field_name == "clarification_prompt":
            return None
        return "mock_value"
    elif annotation is int:
        return 100
    elif annotation is float:
        if field_name == "quality_score":
            return 95.0
        if field_name == "confidence_score":
            return 0.95
        return 95.5
    elif annotation is bool:
        if field_name == "is_ambiguous":
            return False
        if field_name == "is_passed":
            return True
        return False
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
            mock_data[name] = _generate_mock_value_for_type(field.annotation, name)

        return response_schema.model_validate(mock_data)
