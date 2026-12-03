import importlib
from datetime import datetime, timezone

import pytest
from django.apps import apps

from techpourtoutes.models import Beneficiary, Pro

migration = importlib.import_module(
    "techpourtoutes.migrations.0086_pro_and_beneficiary_become_profiles"
)

pytestmark = pytest.mark.django_db

MIGRATION_DAY = datetime(2026, 12, 3, tzinfo=timezone.utc)


def test_profiles_take_the_dates_of_their_account(pro, beneficiary):
    for profile in (pro, beneficiary):
        type(profile).all_objects.filter(pk=profile.pk).update(
            created_at=MIGRATION_DAY, updated_at=MIGRATION_DAY
        )

    migration.copy_account_dates(apps, None)

    for model, profile in ((Pro, pro), (Beneficiary, beneficiary)):
        migrated = model.all_objects.get(pk=profile.pk)
        assert migrated.created_at == profile.user.created_at
        assert migrated.updated_at == profile.user.updated_at
