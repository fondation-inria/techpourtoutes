import runpy
import warnings
from unittest.mock import patch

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
