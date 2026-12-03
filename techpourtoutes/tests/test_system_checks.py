import pytest
from django.core.management import call_command


# The GeneratedField checks read the PostgreSQL server version.
@pytest.mark.django_db
def test_system_checks_raise_no_warning():
    """Dependencies announce deprecations through system checks, which nothing else in CI runs:
    a dependency bump that starts warning fails here, before the release that removes the
    feature does."""
    call_command("check", fail_level="WARNING")
