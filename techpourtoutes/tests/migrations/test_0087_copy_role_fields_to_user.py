from datetime import date

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

BEFORE = [("techpourtoutes", "0085_url_fields_max_length")]
AFTER = [("techpourtoutes", "0089_pro_and_beneficiary_proxies")]


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    executor.loader.build_graph()
    return executor.loader.project_state(targets).apps


@pytest.fixture
def migrate():
    yield _migrate
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _account(**fields):
    email = fields.pop("email")
    return {"username": email, "email": email, "password": "!", **fields}


def test_pros_and_beneficiaries_become_flagged_accounts_keeping_their_answers(migrate):
    before = migrate(BEFORE)
    school = before.get_model("techpourtoutes", "School").objects.create(
        onisep_id="490", name="Université Paris-Saclay"
    )
    pro = before.get_model("techpourtoutes", "Pro").objects.create(
        **_account(email="alice@example.com"),
        structure_type="higher_ed",
        structure_name="Université Paris-Saclay",
        structure_school=school,
        job_title="Chercheuse",
        engagements=["mentor", "workshops"],
    )
    beneficiary = before.get_model("techpourtoutes", "Beneficiary").objects.create(
        **_account(email="jade@example.com"),
        birth_date=date(2008, 3, 15),
        has_requested_training_ambassador=True,
        skip_saved_job_posting_removal_modal=True,
    )
    updated_at = dict(
        before.get_model("techpourtoutes", "User").objects.values_list("pk", "updated_at")
    )

    after = migrate(AFTER)

    User = after.get_model("techpourtoutes", "User")
    assert User.objects.filter(pk=pro.pk).values(
        "is_pro",
        "is_beneficiary",
        "structure_type",
        "structure_name",
        "structure_school",
        "job_title",
        "engagements",
    ).get() == {
        "is_pro": True,
        "is_beneficiary": False,
        "structure_type": "higher_ed",
        "structure_name": "Université Paris-Saclay",
        "structure_school": school.pk,
        "job_title": "Chercheuse",
        "engagements": ["mentor", "workshops"],
    }
    assert User.objects.filter(pk=beneficiary.pk).values(
        "is_pro",
        "is_beneficiary",
        "birth_date",
        "has_requested_training_ambassador",
        "skip_saved_job_posting_removal_modal",
        "skip_clicked_job_posting_removal_modal",
    ).get() == {
        "is_pro": False,
        "is_beneficiary": True,
        "birth_date": date(2008, 3, 15),
        "has_requested_training_ambassador": True,
        "skip_saved_job_posting_removal_modal": True,
        "skip_clicked_job_posting_removal_modal": False,
    }
    assert dict(User.objects.values_list("pk", "updated_at")) == updated_at


def test_going_back_fills_the_pro_and_beneficiary_tables_again(migrate):
    after = migrate(AFTER)
    User = after.get_model("techpourtoutes", "User")
    pro = User.objects.create(
        **_account(email="alice@example.com"),
        is_pro=True,
        structure_type="company",
        job_title="Développeuse",
        engagements=["sponsor"],
    )
    beneficiary = User.objects.create(
        **_account(email="jade@example.com"),
        is_beneficiary=True,
        birth_date=date(2008, 3, 15),
        skip_clicked_job_posting_removal_modal=True,
    )

    before = migrate(BEFORE)

    Pro = before.get_model("techpourtoutes", "Pro")
    Beneficiary = before.get_model("techpourtoutes", "Beneficiary")
    assert Pro.objects.values("pk", "email", "structure_type", "job_title", "engagements").get() == {
        "pk": pro.pk,
        "email": "alice@example.com",
        "structure_type": "company",
        "job_title": "Développeuse",
        "engagements": ["sponsor"],
    }
    assert Beneficiary.objects.values(
        "pk", "birth_date", "skip_clicked_job_posting_removal_modal"
    ).get() == {
        "pk": beneficiary.pk,
        "birth_date": date(2008, 3, 15),
        "skip_clicked_job_posting_removal_modal": True,
    }
