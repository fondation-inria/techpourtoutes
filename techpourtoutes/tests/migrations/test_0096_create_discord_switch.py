import importlib

import pytest
from django.apps import apps
from waffle.models import Switch

migration = importlib.import_module("techpourtoutes.migrations.0096_create_discord_switch")


@pytest.mark.django_db
def test_the_discord_switch_is_created_on():
    Switch.objects.filter(name="discord").delete()

    migration.create_switch(apps, None)

    assert Switch.objects.get(name="discord").active
