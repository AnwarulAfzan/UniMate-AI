import pytest
from httpx import AsyncClient, ASGITransport
from app.config import Settings
from app.main import app
from app.workers.celery_app import celery_app
from app.models import (
    User, LMSConnection, Course, Assignment, AssignmentFile,
    ProcessingJob, AIProviderConfiguration, AIRun, GeneratedFile,
    ReviewResult, Approval, Submission, Notification, ActivityLog,
    AgentConfiguration
)


def test_cors_settings_parsing():
    """Verify CORS origins string and list parsing in Settings."""
    # Test comma-separated string
    s1 = Settings(BACKEND_CORS_ORIGINS="http://example.com, https://app.example.com")
    assert "http://example.com" in s1.BACKEND_CORS_ORIGINS
    assert "https://app.example.com" in s1.BACKEND_CORS_ORIGINS
    assert len(s1.BACKEND_CORS_ORIGINS) == 2

    # Test list directly
    s2 = Settings(BACKEND_CORS_ORIGINS=["http://test.local", "http://another.local"])
    assert len(s2.BACKEND_CORS_ORIGINS) == 2
    assert "http://test.local" in s2.BACKEND_CORS_ORIGINS


def test_celery_production_configuration():
    """Verify Celery task registration, serializer, and periodic beat schedule."""
    assert celery_app.conf.task_serializer == "json"
    assert celery_app.conf.result_serializer == "json"
    assert celery_app.conf.timezone == "UTC"
    assert "poll-moodle-assignments-every-10-min" in celery_app.conf.beat_schedule
    
    beat_task = celery_app.conf.beat_schedule["poll-moodle-assignments-every-10-min"]
    assert beat_task["task"] == "app.workers.lms_tasks.poll_all_active_lms_connections"
    assert beat_task["schedule"] == 600.0


def test_declarative_schema_table_names():
    """Verify all 14 models have proper database table names defined."""
    models = [
        User, LMSConnection, Course, Assignment, AssignmentFile,
        ProcessingJob, AIProviderConfiguration, AIRun, GeneratedFile,
        ReviewResult, Approval, Submission, Notification, ActivityLog,
        AgentConfiguration
    ]
    expected_tables = {
        "users", "lms_connections", "courses", "assignments", "assignment_files",
        "processing_jobs", "ai_provider_configurations", "ai_runs", "generated_files",
        "review_results", "approvals", "submissions", "notifications", "activity_logs",
        "agent_configurations"
    }
    actual_tables = {m.__tablename__ for m in models}
    assert expected_tables == actual_tables


@pytest.mark.asyncio
async def test_system_info_production_capabilities():
    """Verify /system/info exposes all required architectural capabilities."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/system/info")
        assert response.status_code == 200
        data = response.json()
        assert data["project"] == "UniMate AI"
        assert data["features"]["moodle_integration"] == "ready"
        assert data["features"]["multi_agent_pipeline"] == "ready"
        assert data["features"]["independent_qa"] == "enforced"
        assert data["features"]["human_in_the_loop_approval"] == "mandatory"
        assert data["features"]["sandboxed_execution"] == "ready"
        assert "Computer Science & IT" in data["supported_disciplines"]
        assert "Engineering" in data["supported_disciplines"]
