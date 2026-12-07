from celery import Celery
from celery.schedules import crontab
from ..config import settings

celery_app = Celery(
    "chatbot",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.scheduler.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone=settings.timezone,
    enable_utc=True,
    worker_max_tasks_per_child=50,  # recycle workers so the embed model memory is bounded
)

# Beat: evaluate campaigns hourly (only sends what is due that day, de-duplicated).
celery_app.conf.beat_schedule = {
    "evaluate-campaigns-hourly": {
        "task": "app.scheduler.tasks.evaluate_campaigns",
        "schedule": crontab(minute=0),
    },
    # bell alerts for call-backs due today (crontab uses settings.timezone, i.e. IST)
    "callback-reminders-morning": {
        "task": "app.scheduler.tasks.callback_reminders",
        "schedule": crontab(hour=9, minute=0),
    },
}
