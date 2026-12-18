import structlog
from celery import Celery
from celery.schedules import crontab
from celery.signals import (
    before_task_publish,
    celeryd_init,
    setup_logging,
    task_postrun,
    task_prerun,
)
from app.core.sentry import init_sentry
from app.core.config import settings
from app.core.logging import configure_logging

celery_app = Celery(
    "realtime_workspace",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.email_tasks",
        "app.workers.cleanup_tasks",
        "app.workers.analytics_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)

celery_app.conf.beat_schedule = {
    "purge-expired-soft-deleted-workspaces-daily": {
        "task": "purge_expired_soft_deleted_workspaces",
        "schedule": crontab(hour=3, minute=0),
    },
    "rollup-task-analytics-every-15-minutes": {
        "task": "rollup_task_analytics",
        "schedule": crontab(minute="*/15"),
    },
}


# ── Logging for the worker / beat processes ────────────────────────────────
# Connecting to setup_logging tells Celery NOT to install its own log
# configuration, so ours (JSON + request_id) is the one that applies.
@setup_logging.connect
def _configure_worker_logging(**kwargs):
    configure_logging()


# ── Correlation ID propagation ─────────────────────────────────────────────
# Runs in the PUBLISHING process (uvicorn) when .delay() is called:
# copies the current request_id into the message headers.
@before_task_publish.connect
def _inject_request_id(headers=None, **kwargs):
    request_id = structlog.contextvars.get_contextvars().get("request_id")
    if request_id and headers is not None:
        headers["request_id"] = request_id


# Runs in the WORKER just before a task executes: reads the header back
# and binds it so every log line inside the task carries it.
@task_prerun.connect
def _bind_request_id(task=None, task_id=None, **kwargs):
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        request_id=getattr(task.request, "request_id", None),
        task_name=task.name,
        task_id=task_id,
    )


@task_postrun.connect
def _clear_context(**kwargs):
    structlog.contextvars.clear_contextvars()
    
@celeryd_init.connect
def _init_sentry_worker(**kwargs):
    init_sentry()