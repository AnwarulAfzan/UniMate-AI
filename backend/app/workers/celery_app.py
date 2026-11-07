from celery import Celery
from app.config import settings

# Initialize Celery app
celery_app = Celery(
    "unimate_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.workers.lms_tasks",
        "app.workers.workflow_tasks",
    ],
)

# Celery Configuration
celery_app.conf.update(
    task_always_eager=settings.CELERY_ALWAYS_EAGER,
    task_eager_propagates=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes max
    worker_concurrency=4,
    # Periodic Celery Beat Schedule
    beat_schedule={
        "poll-moodle-assignments-every-10-min": {
            "task": "app.workers.lms_tasks.poll_all_active_lms_connections",
            "schedule": 600.0,  # 10 minutes default
        },
    },
)
