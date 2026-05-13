"""
Celery application configuration.
Full task definitions are added in Phase 3 (task 3.3).
"""
from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "wealth_intel",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.tasks.agent_tasks"],
)

celery_app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Worker behaviour
    worker_prefetch_multiplier=1,  # Prevent worker starvation
    task_acks_late=True,           # Acknowledge after completion (safer)
    task_reject_on_worker_lost=True,
    # Result expiry
    result_expires=3600,           # 1 hour
    # Routing
    task_default_queue="default",
    task_queues={
        "default": {"exchange": "default", "routing_key": "default"},
    },
    # Beat schedule (periodic tasks)
    beat_schedule={
        "drop-old-partitions-daily": {
            "task": "app.tasks.agent_tasks.drop_old_partitions_task",
            "schedule": 86400.0,  # Daily (24 hours in seconds)
            "options": {"expires": 3600},  # Task expires after 1 hour if not picked up
        },
        "create-future-partitions-weekly": {
            "task": "app.tasks.agent_tasks.create_future_partitions_task",
            "schedule": 604800.0,  # Weekly (7 days in seconds)
            "options": {"expires": 3600},
        },
    },
)
