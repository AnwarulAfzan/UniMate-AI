from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class AIProviderConfigCreate(BaseModel):
    provider_name: str = Field(..., description="openai, anthropic, gemini, ollama, mock")
    model_name: str = Field(..., description="e.g. gpt-4o, claude-3-5-sonnet, gemini-1.5-flash")
    api_key: Optional[str] = Field(None, description="Secret API key (will be encrypted with AES-256-GCM)")
    api_base_url: Optional[str] = None
    max_tokens: int = 4096
    temperature: Decimal = Decimal("0.20")
    cost_per_1k_input_tokens: Decimal = Decimal("0.000000")
    cost_per_1k_output_tokens: Decimal = Decimal("0.000000")
    is_default: bool = False


class AIProviderConfigResponse(BaseModel):
    id: str
    provider_name: str
    model_name: str
    is_active: bool
    is_default: bool
    api_base_url: Optional[str] = None
    max_tokens: int
    temperature: Decimal
    cost_per_1k_input_tokens: Decimal
    cost_per_1k_output_tokens: Decimal
    has_api_key: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AITestRequest(BaseModel):
    prompt: str = "Explain the Second Law of Thermodynamics in two sentences."
    temperature: float = 0.20


class AITestResponse(BaseModel):
    success: bool
    content: str
    model_name: str
    provider_name: str
    latency_ms: int
    tokens_used: int
    estimated_cost_usd: float


class AIUsageMetricsResponse(BaseModel):
    total_runs: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_cost_usd: float
    avg_latency_ms: int
