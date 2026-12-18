import logging

import sentry_sdk
import structlog
from sentry_sdk.integrations.logging import LoggingIntegration

from app.core.config import settings


def _add_request_id(event, hint):
    """Tag every Sentry event with the current request_id, so an issue in
    Sentry can be matched to the log lines for the same request."""
    request_id = structlog.contextvars.get_contextvars().get("request_id")
    if request_id:
        event.setdefault("tags", {})["request_id"] = request_id
    return event


def init_sentry() -> None:
    if not settings.SENTRY_DSN:
        return   # no DSN → Sentry stays off

    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
        max_request_body_size="never",
        before_send=_add_request_id,
        # SDK 3.x: replaces send_default_pii. Anything not listed here keeps
        # its default, which is permissive, so the sensitive categories are
        # switched off explicitly.
        data_collection={
            "user_info": False,                         # no user id / email / IP
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],                          # no request/response bodies
            "queues": False,                            # no Celery task arguments
            "stack_frame_variables": False,             # no local variable values
        },
        integrations=[
            # level=None: don't ship log lines as Sentry Logs.
            # breadcrumb_level: keep INFO+ lines as breadcrumbs on an error.
            # event_level=None: logger.error() calls don't create issues.
            LoggingIntegration(
                level=None,
                breadcrumb_level=logging.INFO,
                event_level=None,
            ),
        ],
    )