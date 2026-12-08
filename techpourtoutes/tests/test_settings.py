import runpy
import warnings

import redis
from django.conf import Settings, settings
from django.utils.deprecation import RemovedInDjango2028Warning


def test_loading_the_settings_raises_no_deprecation_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RemovedInDjango2028Warning)
        Settings("conf.settings")


def test_redis_cache_connections_retry_a_command_when_the_connection_was_dropped(monkeypatch):
    monkeypatch.setenv("CACHE_URL", "redis://localhost:6379/0")
    cache = runpy.run_path(settings.BASE_DIR / "conf" / "settings.py")["CACHES"]["default"]

    pool = redis.ConnectionPool.from_url(cache["LOCATION"], **cache["OPTIONS"])

    assert pool.make_connection().retry.get_retries() > 0
