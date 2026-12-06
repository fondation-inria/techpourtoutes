from datetime import date

import pytest
from django.urls import reverse

from techpourtoutes.models import TrainingAmbassador, TrainingExperience

pytestmark = pytest.mark.django_db

CHANGELIST = "admin:techpourtoutes_trainingambassador_changelist"


def test_admin_training_ambassador_lists_the_ambassadors_only(
    verified_admin_client, training_ambassador, beneficiary
):
    content = verified_admin_client.get(reverse(CHANGELIST)).content.decode()

    assert "lina@example.com" in content
    assert "jade@example.com" not in content


def test_admin_training_ambassador_shows_her_school_and_her_training(
    verified_admin_client, training_ambassador, higher_ed_school, higher_ed_formation
):
    TrainingExperience.objects.create(
        user=training_ambassador, school=higher_ed_school, formation=higher_ed_formation
    )
    url = reverse("admin:techpourtoutes_trainingambassador_change", args=[training_ambassador.pk])

    content = verified_admin_client.get(url).content.decode()

    assert "Université Paris-Saclay" in content
    assert "Master Informatique" in content


def test_admin_training_ambassador_creates_a_passwordless_ambassador_with_her_birth_date(
    verified_admin_client,
):
    response = verified_admin_client.post(
        reverse("admin:techpourtoutes_trainingambassador_add"),
        {
            "civility": "Madame",
            "first_name": "Zoé",
            "last_name": "Roux",
            "email": "zoe@example.com",
            "birth_date": "2004-05-02",
            "is_active": "on",
            "training_experiences-TOTAL_FORMS": "0",
            "training_experiences-INITIAL_FORMS": "0",
        },
    )

    assert response.status_code == 302
    ambassador = TrainingAmbassador.objects.get(email="zoe@example.com")
    assert not ambassador.is_pro
    assert not ambassador.has_usable_password()
    assert ambassador.birth_date == date(2004, 5, 2)
