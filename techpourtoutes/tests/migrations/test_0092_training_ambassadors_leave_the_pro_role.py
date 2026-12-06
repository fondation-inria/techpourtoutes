import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

BEFORE = [("techpourtoutes", "0091_training_ambassador_role")]
AFTER = [("techpourtoutes", "0092_training_ambassadors_leave_the_pro_role")]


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


def _roles(User, account):
    return User.objects.filter(pk=account.pk).values(
        "is_pro", "is_training_ambassador", "engagements"
    ).get()


def test_training_ambassadors_leave_the_pro_role(migrate):
    User = migrate(BEFORE).get_model("techpourtoutes", "User")
    ambassador = _account(User, "lina@example.com", is_pro=True, engagements=["training_ambassador"])
    mentor = _account(User, "alice@example.com", is_pro=True, engagements=["mentor"])
    updated_at = dict(User.objects.values_list("pk", "updated_at"))

    User = migrate(AFTER).get_model("techpourtoutes", "User")

    assert _roles(User, ambassador) == {
        "is_pro": False,
        "is_training_ambassador": True,
        "engagements": [],
    }
    assert _roles(User, mentor) == {
        "is_pro": True,
        "is_training_ambassador": False,
        "engagements": ["mentor"],
    }
    assert dict(User.objects.values_list("pk", "updated_at")) == updated_at


def test_training_ambassadors_leave_their_structure_behind(migrate):
    User = migrate(BEFORE).get_model("techpourtoutes", "User")
    ambassador = _account(
        User,
        "lina@example.com",
        is_pro=True,
        engagements=["training_ambassador"],
        structure_type="higher_ed",
        structure_name="Université Paris-Saclay",
    )
    mentor = _account(
        User, "alice@example.com", is_pro=True, structure_type="company", structure_name="Inria"
    )

    User = migrate(AFTER).get_model("techpourtoutes", "User")

    structures = {
        account["pk"]: account
        for account in User.objects.values("pk", "structure_type", "structure_name")
    }
    assert structures[ambassador.pk] == {
        "pk": ambassador.pk,
        "structure_type": "",
        "structure_name": "",
    }
    assert structures[mentor.pk]["structure_name"] == "Inria"


def test_pros_and_training_ambassadors_adhered_to_the_manifesto_when_they_signed_up(migrate):
    User = migrate(BEFORE).get_model("techpourtoutes", "User")
    ambassador = _account(User, "lina@example.com", is_pro=True, engagements=["training_ambassador"])
    pro = _account(User, "alice@example.com", is_pro=True)
    beneficiary = _account(User, "jade@example.com", is_beneficiary=True)

    User = migrate(AFTER).get_model("techpourtoutes", "User")

    signed_at = dict(User.objects.values_list("pk", "manifesto_signed_at"))
    created_at = dict(User.objects.values_list("pk", "created_at"))
    assert signed_at[ambassador.pk] == created_at[ambassador.pk]
    assert signed_at[pro.pk] == created_at[pro.pk]
    assert signed_at[beneficiary.pk] is None


def test_going_back_makes_training_ambassadors_pros_again(migrate):
    User = migrate(AFTER).get_model("techpourtoutes", "User")
    ambassador = _account(User, "lina@example.com", is_training_ambassador=True)
    updated_at = dict(User.objects.values_list("pk", "updated_at"))

    User = migrate(BEFORE).get_model("techpourtoutes", "User")

    assert _roles(User, ambassador) == {
        "is_pro": True,
        "is_training_ambassador": False,
        "engagements": ["training_ambassador"],
    }
    assert dict(User.objects.values_list("pk", "updated_at")) == updated_at
