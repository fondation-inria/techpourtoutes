import pytest
from django.contrib.auth.models import Group
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

BEFORE = [("techpourtoutes", "0093_user_training_ambassador_status")]
AFTER = [("techpourtoutes", "0094_approve_existing_training_ambassadors")]


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    executor.loader.build_graph()
    return executor.loader.project_state(targets).apps


@pytest.fixture
def migrate():
    yield _migrate
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _account(User, email, **fields):
    return User.objects.create(username=email, email=email, password="!", **fields)


def test_the_training_ambassadors_signed_up_so_far_are_approved(migrate):
    User = migrate(BEFORE).get_model("techpourtoutes", "User")
    ambassador = _account(User, "lina@example.com", is_training_ambassador=True)
    beneficiary = _account(User, "jade@example.com", is_beneficiary=True)
    updated_at = dict(User.objects.values_list("pk", "updated_at"))

    User = migrate(AFTER).get_model("techpourtoutes", "User")

    statuses = dict(User.objects.values_list("pk", "training_ambassador_status"))
    assert statuses == {ambassador.pk: "approved", beneficiary.pk: ""}
    assert dict(User.objects.values_list("pk", "updated_at")) == updated_at


def test_a_chargee_de_mission_may_decide_on_a_training_ambassador_request(migrate):
    migrate(BEFORE)
    migrate(AFTER)

    codenames = set(
        Group.objects.get(name="Chargée de mission").permissions.values_list("codename", flat=True)
    )
    assert {
        "view_trainingambassador",
        "change_trainingambassador",
        "view_trainingexperience",
    } <= codenames
    assert "delete_trainingambassador" not in codenames
