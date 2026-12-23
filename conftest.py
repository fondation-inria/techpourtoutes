import itertools
import os

import pytest
from pytest_django.plugin import pytest_collection_modifyitems as sort_as_django_does

# Playwright's sync API keeps an event loop running on the test thread, which trips Django's
# async-safety guard on ordinary (synchronous) DB access. Allow it: the guard only fires under
# a running loop, so this is a no-op for the non-browser tests.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "1")


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(items):
    """pytest-django sorts the transactional tests last, as their flush wipes what the data
    migrations created. pytest then regroups the tests sharing a session-scoped parameter —
    pytest-playwright's browser — which may pull the e2e tests back in the middle: sort again."""
    sort_as_django_does(items)


@pytest.fixture(scope="session")
def django_db_modify_db_settings():
    """Each process — a suite, or one of its xdist workers — numbers its test database with the
    first number no other process holds, through a Postgres advisory lock kept until it ends.
    Suites thus run side by side, and a process killed midway releases its number along with its
    connection: the next one to take it recreates that database, so none piles up. The lock is
    taken in the `postgres` database, as advisory locks only conflict within one database."""
    from django.db import connections

    database = connections["default"]
    base = f"test_{database.settings_dict['NAME']}"
    lock = database.get_new_connection({**database.get_connection_params(), "dbname": "postgres"})
    lock.autocommit = True
    number = next(number for number in itertools.count() if _take(lock, base, number))
    database.settings_dict.setdefault("TEST", {})["NAME"] = f"{base}_{number}"
    yield
    lock.close()


def _take(lock, base, number):
    with lock.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(hashtext(%s), %s)", [base, number])
        return cursor.fetchone()[0]


@pytest.fixture(autouse=True)
def clear_cache(settings):
    # Force in-memory cache so tests never hit a real server (CACHE_URL may be set in .env);
    # reset the rate-limit counters between tests so they don't leak across them.
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    from django.core.cache import cache

    cache.clear()


@pytest.fixture(autouse=True, scope="session")
def public_file_fields_follow_storages():
    """A file field calls its `storage=` callable once, at import, so it would keep the buckets
    of the `.env` — staging's, on a laptop. Point it at whatever storage each test sets up."""
    from django.apps import apps
    from django.core.files.storage import storages
    from django.core.signals import setting_changed
    from django.db.models import FileField

    from techpourtoutes.utils.object_storage import public_storage

    fields = [
        field
        for model in apps.get_models()
        for field in model._meta.get_fields()
        if isinstance(field, FileField)
        and getattr(field, "_storage_callable", None) is public_storage
    ]

    def repoint(*, setting, **kwargs):
        if setting == "STORAGES":
            for field in fields:
                field.storage = storages["public"]

    setting_changed.connect(repoint)
    yield
    setting_changed.disconnect(repoint)


@pytest.fixture(autouse=True)
def use_simple_static_storage(settings):
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "public": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.fixture(autouse=True)
def disable_https_redirect(settings):
    # pytest-django forces DEBUG=False, which activates SECURE_SSL_REDIRECT and would
    # 301-redirect every test-client request (the test client speaks plain HTTP).
    settings.SECURE_SSL_REDIRECT = False


@pytest.fixture(autouse=True)
def random_verification_codes(settings):
    # FIXED_VERIFICATION_CODE may be set in .env for local logins; tests need real codes.
    settings.FIXED_VERIFICATION_CODE = ""


@pytest.fixture(autouse=True)
def celery_eager(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.CELERY_TASK_EAGER_PROPAGATES = True
    settings.BREVO_API_KEY = "test"
    settings.BREVO_PRO_LIST_ID = 42
    settings.BREVO_BENEFICIARY_LIST_ID = 43
    settings.BREVO_TRAINING_AMBASSADOR_LIST_ID = 77
    settings.BREVO_MANIFESTE_LIST_ID = 16
    settings.BREVO_SYNC_ENABLED = True


@pytest.fixture(autouse=True)
def mock_brevo_sdk():
    from unittest.mock import patch

    with patch("techpourtoutes.clients.brevo.Brevo") as mock:
        yield mock
