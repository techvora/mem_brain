from celery import Celery
from celery.schedules import crontab
from app.config import settings

celery_app = Celery(
    "executive_assistant",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.tasks.memory_tasks",
        "app.tasks.proactive_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "nightly-consolidation": {
            "task": "app.tasks.memory_tasks.consolidate_memories",
            "schedule": crontab(hour=2, minute=0),
            "kwargs": {"owner_id": "all"},
        },
        "nightly-expire": {
            "task": "app.tasks.memory_tasks.expire_old_memories",
            "schedule": crontab(hour=3, minute=0),
        },
    },
)
