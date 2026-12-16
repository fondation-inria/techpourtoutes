import importlib
from datetime import date

import pytest
from django.apps import apps

from techpourtoutes.models import ManifesteSignature

migration = importlib.import_module(
    "techpourtoutes.migrations.0088_manifeste_signatures_from_brevo"
)

pytestmark = pytest.mark.django_db


def test_brevo_signatories_who_are_not_pros_become_signatures():
    ManifesteSignature.objects.all().delete()

    migration.create_brevo_signatures(apps, None)

    assert ManifesteSignature.objects.count() == 56
    assert not ManifesteSignature.objects.filter(created_at__date__gt=date(2026, 9, 29)).exists()
