from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

BEFORE = [("techpourtoutes", "0097_user_discord_terms_accepted_at")]
AFTER = [("techpourtoutes", "0099_training_experience_dates_required")]

PARIS = ZoneInfo("Europe/Paris")


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    executor.loader.build_graph()
    return executor.loader.project_state(targets).apps


@pytest.fixture
def migrate():
    yield _migrate
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _experience(apps, email, created_at, start_date=None, end_date=None):
    User = apps.get_model("techpourtoutes", "User")
    TrainingExperience = apps.get_model("techpourtoutes", "TrainingExperience")
    user = User.objects.create(username=email, email=email, password="!")
    experience = TrainingExperience.objects.create(
        user=user,
        out_of_scope_school_name="École",
        out_of_scope_formation_name="Licence",
        start_date=start_date,
        end_date=end_date,
    )
    TrainingExperience.objects.filter(pk=experience.pk).update(created_at=created_at)
    return experience.pk


def test_an_undated_experience_gets_the_school_year_it_was_created_in(migrate):
    apps = migrate(BEFORE)
    june = _experience(apps, "juin@example.com", datetime(2026, 6, 15, tzinfo=PARIS))
    september = _experience(
        apps, "septembre@example.com", datetime(2026, 9, 1, 0, 30, tzinfo=PARIS)
    )
    dated = _experience(
        apps,
        "datee@example.com",
        datetime(2026, 6, 15, tzinfo=PARIS),
        start_date=date(2019, 9, 1),
        end_date=date(2020, 8, 31),
    )

    TrainingExperience = migrate(AFTER).get_model("techpourtoutes", "TrainingExperience")

    dates = {pk: (start, end) for pk, start, end in TrainingExperience.objects.values_list(
        "pk", "start_date", "end_date"
    )}
    assert dates == {
        june: (date(2025, 9, 1), date(2026, 8, 31)),
        september: (date(2026, 9, 1), date(2027, 8, 31)),
        dated: (date(2019, 9, 1), date(2020, 8, 31)),
    }
