from celery import Celery
from app.config import settings

celery_app = Celery(
    "studybuddy_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # Ensure Celery imports the tasks module on startup
    imports=["app.tasks.export_tasks"],  # or "app.tasks" depending on your file path
)

# Auto-discover as backup
celery_app.autodiscover_tasks(["app.tasks"])