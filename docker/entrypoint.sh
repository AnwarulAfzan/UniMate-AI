#!/bin/sh
set -e

# Ensure storage directories exist
mkdir -p /app/storage/uploads /app/storage/generated 2>/dev/null || true

# If running backend or uvicorn, run database migrations first
if [ "$1" = "backend" ] || [ "$1" = "uvicorn" ]; then
    echo "==> Running database migrations via Alembic..."
    alembic upgrade head || echo "Alembic migration warning: continuing anyway..."
    
    echo "==> Starting UniMate AI Backend Server..."
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS:-4}
elif [ "$1" = "worker" ]; then
    echo "==> Starting Celery Worker..."
    exec celery -A app.workers.celery_app.celery_app worker -l ${LOG_LEVEL:-info} -c ${CELERY_CONCURRENCY:-4}
elif [ "$1" = "beat" ]; then
    echo "==> Starting Celery Beat Scheduler..."
    exec celery -A app.workers.celery_app.celery_app beat -l ${LOG_LEVEL:-info}
else
    # Execute any custom command passed
    exec "$@"
fi
