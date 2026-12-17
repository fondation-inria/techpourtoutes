import json
import os
import runpy
import subprocess
import sys
import warnings
from unittest.mock import patch

import pytest
from django.conf import Settings, settings
from django.core.cache.backends.redis import RedisCache
from django.utils.deprecation import RemovedInDjango2028Warning
from redis.connection import Connection
from redis.exceptions import ConnectionError


def test_loading_the_settings_raises_no_deprecation_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RemovedInDjango2028Warning)
        Settings("conf.settings")


def test_redis_cache_retries_a_command_when_the_connection_was_dropped(monkeypatch):
    monkeypatch.setenv("CACHE_URL", "redis://localhost:6379/0")
    params = runpy.run_path(settings.BASE_DIR / "conf" / "settings.py")["CACHES"]["default"]
    cache = RedisCache(params["LOCATION"], params)

    with (
        patch.object(Connection, "connect"),
        patch.object(
            Connection, "send_packed_command", side_effect=[ConnectionError("Broken pipe"), None]
        ),
        patch.object(Connection, "read_response", return_value=b"1"),
    ):
        assert cache.get("key") == 1


@pytest.fixture(scope="module")
def sentry_items():
    """What our settings send to Sentry: a failing view, a failing task and two logs."""
    process = subprocess.run(
        [sys.executable, "-m", "techpourtoutes.tests.sentry_events"],
        cwd=settings.BASE_DIR,
        env={
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "conf.settings",
            "SENTRY_DSN": "https://public@o1.ingest.de.sentry.io/2",
            "ALLOWED_HOSTS": "testserver",
        },
        capture_output=True,
        text=True,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def _sentry_event(items, message):
    return next(
        item["payload"]
        for item in items
        if item["type"] == "event" and _sentry_message(item["payload"]) == message
    )


def _sentry_message(event):
    if "exception" in event:
        return event["exception"]["values"][-1]["value"]
    return event["logentry"]["formatted"]


def test_sentry_receives_no_personal_data_of_a_failing_request(sentry_items):
    event = _sentry_event(sentry_items, "view failed")

    assert "user" not in event
    assert "data" not in event["request"]
    assert "cookies" not in event["request"]
    assert event["request"]["url"] == "https://testserver/failing/[Filtered]/"
    request = json.dumps(event["request"])
    for personal in ("body-", "cookie-", "header-authorization", "-token", "203.0.113"):
        assert personal not in request


@pytest.mark.parametrize("message", ["view failed", "task failed"])
def test_sentry_receives_a_stack_trace_without_its_local_variables(sentry_items, message):
    event = _sentry_event(sentry_items, message)

    frames = event["exception"]["values"][-1]["stacktrace"]["frames"]
    assert frames
    assert not any("vars" in frame for frame in frames)


def test_sentry_receives_a_failing_task_without_its_arguments(sentry_items):
    event = _sentry_event(sentry_items, "task failed")

    assert event["transaction"].endswith("failing_task")
    assert "task-argument" not in json.dumps(event["extra"])


def test_sentry_receives_an_error_log_as_an_event_without_stack_trace(sentry_items):
    event = _sentry_event(sentry_items, "import failed: no answer")

    assert event["level"] == "error"
    assert "threads" not in event


def test_sentry_receives_no_other_log(sentry_items):
    assert "log" not in {item["type"] for item in sentry_items}
    assert "import started" not in json.dumps(sentry_items)
