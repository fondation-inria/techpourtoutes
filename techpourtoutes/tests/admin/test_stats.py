import pytest

from techpourtoutes.admin.stats import pro_stats, users_stats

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
