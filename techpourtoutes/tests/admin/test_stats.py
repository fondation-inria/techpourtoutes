from datetime import timedelta

import pytest
from django.utils import timezone

from techpourtoutes.admin.stats import manifeste_stats, pro_stats, users_stats
from techpourtoutes.models import ManifesteSignature, User

pytestmark = pytest.mark.django_db


def _totals(stats):
    return {stat["label"]: stat["total"] for stat in [stats["total"], *stats["breakdown"]]}


def test_users_stats_count_each_role(pro, training_ambassador, beneficiary):
    assert _totals(users_stats()) == {
        "Utilisateurs enregistrés": 3,
        "Bénéficiaires": 1,
        "Pros": 1,
        "Ambassadrices étudiantes": 1,
    }


def test_pro_stats_leave_the_training_ambassadors_out(pro, training_ambassador):
    assert _totals(pro_stats())["Pros"] == 1
    assert "Ambassadrices étudiantes" not in _totals(pro_stats())


def _recent(stats):
    return {stat["label"]: stat["recent"] for stat in [stats["total"], *stats["breakdown"]]}


@pytest.fixture
def sign_page(sign_manifeste):
    def sign(email, *, days_ago=0):
        signature = sign_manifeste(email)
        ManifesteSignature.objects.filter(pk=signature.pk).update(created_at=_days_ago(days_ago))

    return sign


def _joined(user, *, days_ago):
    """She adhered to the manifeste as she signed up."""
    User.all_objects.filter(pk=user.pk).update(
        created_at=_days_ago(days_ago), manifesto_signed_at=_days_ago(days_ago)
    )


def _days_ago(days):
    return timezone.now() - timedelta(days=days)


def test_manifeste_stats_add_up_the_page_the_pros_and_the_ambassadors(
    pro, training_ambassador, sign_page
):
    _joined(pro, days_ago=2)
    _joined(training_ambassador, days_ago=40)
    sign_page("ada@example.com")
    sign_page("grace@example.com", days_ago=31)

    assert _totals(manifeste_stats()) == {
        "Nombre de signatures totales du manifeste": 4,
        "Signatures via la page manifeste": 2,
        "Signataires engagées ensuite": 0,
    }
    assert _recent(manifeste_stats()) == {
        "Nombre de signatures totales du manifeste": 2,
        "Signatures via la page manifeste": 1,
        "Signataires engagées ensuite": 0,
    }


def test_manifeste_stats_leave_out_the_accounts_that_never_adhered(pro, training_ambassador):
    assert _totals(manifeste_stats())["Nombre de signatures totales du manifeste"] == 0


def test_manifeste_stats_leave_out_a_deleted_account(pro):
    _joined(pro, days_ago=2)
    pro.refresh_from_db()
    pro.soft_delete()

    assert _totals(manifeste_stats())["Nombre de signatures totales du manifeste"] == 0


def test_manifeste_stats_count_a_signatory_who_joins_later_once_where_she_first_signed(
    pro, sign_page
):
    sign_page(pro.email, days_ago=40)
    _joined(pro, days_ago=2)

    assert _totals(manifeste_stats()) == {
        "Nombre de signatures totales du manifeste": 1,
        "Signatures via la page manifeste": 1,
        "Signataires engagées ensuite": 1,
    }
    assert _recent(manifeste_stats())["Nombre de signatures totales du manifeste"] == 0
    assert _recent(manifeste_stats())["Signataires engagées ensuite"] == 1


def test_manifeste_stats_count_a_pro_who_signs_the_page_afterwards_once(pro, sign_page):
    _joined(pro, days_ago=40)
    sign_page(pro.email)

    assert _totals(manifeste_stats()) == {
        "Nombre de signatures totales du manifeste": 1,
        "Signatures via la page manifeste": 1,
        "Signataires engagées ensuite": 0,
    }
