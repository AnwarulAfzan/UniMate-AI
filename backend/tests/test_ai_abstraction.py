from decimal import Decimal
import httpx
import pytest
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai import AIProviderConfiguration
from app.models.assignment import Assignment
from app.models.course import Course
from app.models.job import ProcessingJob
from app.models.lms import LMSConnection
from app.models.user import User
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
    TaskType,
)
from app.services.ai.manager import AIModelManager
from app.services.ai.tracker import AIUsageTracker
from app.services.auth_service import encrypt_secret, hash_password


class SampleSolutionSchema(BaseModel):
    title: str
    steps: list[str]
    estimated_grade: float
    is_verified: bool


# --- MOCK TRANSPORTS FOR PROVIDERS ---

def mock_openai_transport(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-mock",
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": '{"title": "OpenAI Solution", "steps": ["Step 1", "Step 2"], "estimated_grade": 96.0, "is_verified": true}',
                    }
                }
            ],
            "usage": {"prompt_tokens": 120, "completion_tokens": 60},
        },
    )


def mock_anthropic_transport(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "msg-mock",
            "content": [{"type": "text", "text": "Anthropic Claude generated academic response."}],
            "usage": {"input_tokens": 150, "output_tokens": 75},
        },
    )


def mock_gemini_transport(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "candidates": [
                {"content": {"parts": [{"text": "Gemini generated academic response."}]}}
            ],
            "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 45},
        },
    )


def mock_ollama_transport(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "message": {"role": "assistant", "content": "Ollama local model response."},
            "prompt_eval_count": 80,
            "eval_count": 40,
        },
    )


# --- ADAPTER TESTS ---

@pytest.mark.asyncio
async def test_mock_adapter_generate_text_and_structured():
    mock_prov = MockAIProvider(
        model_name="mock-fast-v1",
        canned_response="Calculated thermal efficiency is 42.5%.",
    )
    messages = [AIMessage(role="user", content="Calculate efficiency.")]

    # 1. Text generation
    resp = await mock_prov.generate_text(messages)
    assert resp.content == "Calculated thermal efficiency is 42.5%."
    assert resp.model_name == "mock-fast-v1"
    assert resp.provider_name == AIProviderType.MOCK.value
    assert resp.usage.prompt_tokens > 0

    # 2. Structured generation
    structured = await mock_prov.generate_structured(messages, SampleSolutionSchema)
    assert isinstance(structured, SampleSolutionSchema)
    assert structured.is_verified is True


@pytest.mark.asyncio
async def test_openai_adapter_structured():
    transport = httpx.MockTransport(mock_openai_transport)
    adapter = OpenAIAdapter(
        model_name="gpt-4o-mini",
        api_key="sk-mock",
        transport=transport,
    )
    messages = [AIMessage(role="user", content="Draft assignment plan.")]
    result = await adapter.generate_structured(messages, SampleSolutionSchema)
    assert result.title == "OpenAI Solution"
    assert len(result.steps) == 2
    assert result.estimated_grade == 96.0


@pytest.mark.asyncio
async def test_anthropic_adapter_text():
    transport = httpx.MockTransport(mock_anthropic_transport)
    adapter = AnthropicAdapter(
        model_name="claude-3-5-sonnet",
        api_key="sk-ant-mock",
        transport=transport,
    )
    messages = [
        AIMessage(role="system", content="You are an engineering tutor."),
        AIMessage(role="user", content="Explain Bernoulli equation."),
    ]
    resp = await adapter.generate_text(messages)
    assert "Anthropic Claude" in resp.content
    assert resp.usage.prompt_tokens == 150
    assert resp.usage.completion_tokens == 75


@pytest.mark.asyncio
async def test_gemini_adapter_text():
    transport = httpx.MockTransport(mock_gemini_transport)
    adapter = GeminiAdapter(
        model_name="gemini-1.5-flash",
        api_key="gemini-mock",
        transport=transport,
    )
    messages = [AIMessage(role="user", content="Summarize findings.")]
    resp = await adapter.generate_text(messages)
    assert "Gemini generated" in resp.content
    assert resp.usage.prompt_tokens == 90


@pytest.mark.asyncio
async def test_ollama_adapter_text():
    transport = httpx.MockTransport(mock_ollama_transport)
    adapter = OllamaAdapter(
        model_name="llama3.2:latest",
        transport=transport,
    )
    messages = [AIMessage(role="user", content="Hello local model")]
    resp = await adapter.generate_text(messages)
    assert "Ollama local model" in resp.content
    assert resp.usage.estimated_cost_usd == Decimal("0.000000")


# --- MODEL MANAGER & FAILOVER TESTS ---

@pytest.mark.asyncio
async def test_model_manager_failover_cascade(db_session: AsyncSession):
    manager = AIModelManager(db_session)

    # Primary provider fails (simulated outage or 429)
    failing_primary = MockAIProvider(model_name="primary-failing", should_fail=True)
    # Secondary provider succeeds
    healthy_secondary = MockAIProvider(model_name="secondary-healthy", canned_response="Fallback succeeded!")

    manager.register_provider("primary", failing_primary)
    manager.register_provider("secondary", healthy_secondary)

    messages = [AIMessage(role="user", content="Test failover.")]
    response = await manager.execute_text_generation(
        task_type=TaskType.CONTENT_GENERATION,
        agent_name="ContentGenerationAgent",
        messages=messages,
    )

    assert response.content == "Fallback succeeded!"
    assert response.model_name == "secondary-healthy"
    assert failing_primary.call_count == 1
    assert healthy_secondary.call_count == 1


# --- USAGE TRACKER TESTS ---

@pytest.mark.asyncio
async def test_ai_usage_tracking_and_assignment_cost(db_session: AsyncSession):
    # 1. Setup user, course, assignment, and job
    user = User(
        email="usage_student@university.edu",
        hashed_password=hash_password("Password123!"),
        full_name="Jordan Case",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    conn = LMSConnection(
        user_id=user.id,
        lms_type="moodle",
        base_url="https://moodle.test.edu",
        encrypted_token=encrypt_secret("test_tok"),
    )
    db_session.add(conn)
    await db_session.commit()

    course = Course(
        lms_connection_id=conn.id,
        external_course_id="MATH-401",
        course_name="Differential Equations",
    )
    db_session.add(course)
    await db_session.commit()

    assignment = Assignment(
        course_id=course.id,
        external_assignment_id="HW_1",
        title="Euler Method Numerical Solution",
    )
    db_session.add(assignment)
    await db_session.commit()

    job = ProcessingJob(
        assignment_id=assignment.id,
        job_type="generation_and_qa",
        status="RUNNING",
    )
    db_session.add(job)
    await db_session.commit()

    # 2. Record simulated AI runs
    mock_resp1 = AIResponse(
        content="Step 1 completed",
        model_name="mock-model",
        provider_name="mock",
        usage=dict(prompt_tokens=500, completion_tokens=200, total_tokens=700, estimated_cost_usd=Decimal("0.001200")), # type: ignore
        latency_ms=120,
    )
    mock_resp2 = AIResponse(
        content="QA check completed",
        model_name="mock-model",
        provider_name="mock",
        usage=dict(prompt_tokens=800, completion_tokens=400, total_tokens=1200, estimated_cost_usd=Decimal("0.002400")), # type: ignore
        latency_ms=250,
    )

    await AIUsageTracker.record_run(db_session, agent_name="MathAgent", response=mock_resp1, job_id=job.id)
    await AIUsageTracker.record_run(db_session, agent_name="QualityAssuranceAgent", response=mock_resp2, job_id=job.id)

    # 3. Check summary metrics
    metrics = await AIUsageTracker.get_summary_metrics(db_session)
    assert metrics["total_runs"] >= 2
    assert metrics["total_tokens"] >= 1900
    assert metrics["total_cost_usd"] > 0

    # 4. Check assignment specific cost
    assign_cost = await AIUsageTracker.get_assignment_cost_summary(db_session, assignment.id)
    assert assign_cost["assignment_id"] == assignment.id
    assert assign_cost["total_runs"] == 2
    assert assign_cost["total_tokens"] == 1900
    assert "MathAgent" in assign_cost["agent_breakdown"]
    assert "QualityAssuranceAgent" in assign_cost["agent_breakdown"]


# --- API ENDPOINTS TESTS ---

@pytest.mark.asyncio
async def test_ai_api_endpoints(client: httpx.AsyncClient):
    # Register superuser
    reg_res = await client.post("/api/v1/auth/register", json={
        "email": "ai_admin@university.edu",
        "password": "AdminPassword123!",
        "full_name": "AI Admin"
    })
    assert reg_res.status_code == 201

    login_res = await client.post("/api/v1/auth/login", json={
        "email": "ai_admin@university.edu",
        "password": "AdminPassword123!"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create a new provider config (Mock provider for tests)
    create_res = await client.post("/api/v1/ai/providers", json={
        "provider_name": "mock",
        "model_name": "mock-test-model",
        "api_key": "mock-secret-key",
        "max_tokens": 2048,
        "temperature": 0.2,
        "is_default": True
    }, headers=headers)
    assert create_res.status_code == 201
    cfg_data = create_res.json()
    assert cfg_data["model_name"] == "mock-test-model"
    assert cfg_data["is_default"] is True
    assert cfg_data["has_api_key"] is True
    assert "mock-secret-key" not in create_res.text  # Key never leaked!

    config_id = cfg_data["id"]

    # 2. List providers
    list_res = await client.get("/api/v1/ai/providers", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    # 3. Test provider probe
    test_probe_res = await client.post(
        f"/api/v1/ai/providers/{config_id}/test",
        json={"prompt": "Test probe message."},
        headers=headers,
    )
    assert test_probe_res.status_code == 200
    probe_data = test_probe_res.json()
    assert probe_data["success"] is True
    assert probe_data["model_name"] == "mock-test-model"

    # 4. Get usage metrics
    usage_res = await client.get("/api/v1/ai/usage", headers=headers)
    assert usage_res.status_code == 200
    assert "total_runs" in usage_res.json()
