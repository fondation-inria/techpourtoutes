"""Prints, as JSON, what our settings send to Sentry. Run by `test_settings` in a process of its
own: the SDK patches Django, Celery and logging for good, which would leak into the suite."""

import json
import logging

import django
import sentry_sdk
from celery import shared_task
from django.conf import settings
from django.core.handlers.wsgi import WSGIHandler
from django.test import RequestFactory
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from sentry_sdk.transport import Transport


class RecordingTransport(Transport):
    def __init__(self):
        super().__init__()
        self.items = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            self.items.append({"type": item.type, "payload": json.loads(item.get_bytes())})


@csrf_exempt
def failing_view(request, token):
    # Only there to be read in the stack trace.
    event_pk, slug, step, status = "local-pk", "local-slug", "local-step", "local-status"  # noqa: F841
    email = "local-email"  # noqa: F841
    raise ValueError("view failed")


@shared_task
def failing_task(beneficiary_pk, email):
    raise ValueError("task failed")


class urlconf:
    urlpatterns = [path("failing/<str:token>/", failing_view)]


def request_failing_view():
    request = RequestFactory().post(
        "/failing/path-token/?q=lycee&token=query-token",
        {"email": "body-email", "code": "body-code"},
        secure=True,
        headers={
            "cookie": "sessionid=cookie-session; other=cookie-other",
            "authorization": "header-authorization",
            "x-forwarded-for": "203.0.113.1",
            "x-real-ip": "203.0.113.2",
            "referer": "https://testserver/failing/referer-token/",
        },
        REMOTE_ADDR="203.0.113.3",
    )
    WSGIHandler()(request.environ, lambda status, headers: None)


if __name__ == "__main__":
    django.setup()
    settings.ROOT_URLCONF = urlconf
    # The request carries a session cookie, which a database session would look up in a database
    # this process does not have.
    settings.SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
    transport = sentry_sdk.get_client().transport = RecordingTransport()

    request_failing_view()
    failing_task.apply(kwargs={"beneficiary_pk": "task-pk", "email": "task-email"}, throw=False)
    logger = logging.getLogger("techpourtoutes.management.commands")
    logger.info("import started")
    logger.error("import failed: %s", "no answer")
    sentry_sdk.flush()

    print(json.dumps(transport.items))
