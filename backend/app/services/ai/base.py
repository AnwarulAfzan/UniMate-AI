from abc import ABC, abstractmethod
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional, Type, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)


class AIProviderType(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    OLLAMA = "ollama"
    MOCK = "mock"


class TaskType(str, Enum):
    CLASSIFICATION = "classification"
    REQUIREMENT_EXTRACTION = "requirement_extraction"
    CONTENT_GENERATION = "content_generation"
    PROGRAMMING = "programming"
    MATH_ENGINEERING = "math_engineering"
    REPORT_PREPARATION = "report_preparation"
    DEBUG_CORRECTION = "debug_correction"
    INDEPENDENT_QA = "independent_qa"


class AIMessage(BaseModel):
    role: str = Field(..., description="'system', 'user', or 'assistant'")
    content: str


class AIGenerationOptions(BaseModel):
    temperature: float = 0.20
    max_tokens: int = 4096
    timeout_seconds: float = 60.0
    top_p: Optional[float] = None
    response_schema: Optional[Type[BaseModel]] = None


class AITokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: Decimal = Decimal("0.000000")


class AIResponse(BaseModel):
    content: str
    structured_data: Optional[Dict[str, Any]] = None
    model_name: str
    provider_name: str
    usage: AITokenUsage
    latency_ms: int = 0


class BaseAIProvider(ABC):
    """Abstract base class for all AI provider adapters."""

    def __init__(
        self,
        model_name: str,
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = None,
        cost_per_1k_input: Decimal = Decimal("0.00"),
        cost_per_1k_output: Decimal = Decimal("0.00"),
    ):
        self.model_name = model_name
        self.api_key = api_key
        self.api_base_url = api_base_url
        self.cost_per_1k_input = cost_per_1k_input
        self.cost_per_1k_output = cost_per_1k_output

    @property
    @abstractmethod
    def provider_type(self) -> AIProviderType:
        """Return the unique provider type enum."""
        pass

    @abstractmethod
    async def generate_text(
        self,
        messages: List[AIMessage],
        options: Optional[AIGenerationOptions] = None,
    ) -> AIResponse:
        """Generate a text response from the model."""
        pass

    @abstractmethod
    async def generate_structured(
        self,
        messages: List[AIMessage],
        response_schema: Type[T],
        options: Optional[AIGenerationOptions] = None,
    ) -> T:
        """Generate a response that conforms strictly to a given Pydantic schema."""
        pass

    def estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> Decimal:
        """Calculate estimated cost in USD based on configured token rates."""
        input_cost = (Decimal(str(prompt_tokens)) / Decimal("1000")) * self.cost_per_1k_input
        output_cost = (Decimal(str(completion_tokens)) / Decimal("1000")) * self.cost_per_1k_output
        return (input_cost + output_cost).quantize(Decimal("0.000001"))

    def count_tokens(self, text: str) -> int:
        """Heuristic token estimation (~4 characters per token). Override for precise tokenizers."""
        if not text:
            return 0
        return max(1, len(text) // 4)
