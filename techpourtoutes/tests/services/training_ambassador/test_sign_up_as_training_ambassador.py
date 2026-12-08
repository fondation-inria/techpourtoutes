import pytest
from django.core import mail
from django.test import override_settings
from django.utils import timezone

from techpourtoutes.models import Level, TrainingExperience, User
from techpourtoutes.services.training_ambassador.sign_up_as_training_ambassador import (
    SignUpAsTrainingAmbassador,
)
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def partner_school_training(beneficiary, higher_ed_school, higher_ed_formation):
    return TrainingExperience.objects.create(
        user=beneficiary,
        school=higher_ed_school,
        formation=higher_ed_formation,
        level=Level.BAC_3,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )


@pytest.mark.usefixtures("partner_school_training")
def test_makes_a_beneficiary_of_a_partner_school_a_training_ambassador(beneficiary):
    result = SignUpAsTrainingAmbassador(user=beneficiary, phone="0698765432")

    assert result.success
    beneficiary = User.objects.get(pk=beneficiary.pk)
    assert beneficiary.is_training_ambassador
    assert beneficiary.is_beneficiary
    assert beneficiary.phone == "+33698765432"


@pytest.mark.usefixtures("partner_school_training")
def test_signs_the_manifesto_on_her_behalf(beneficiary):
    SignUpAsTrainingAmbassador(user=beneficiary, phone="")

    signed_at = User.objects.get(pk=beneficiary.pk).manifesto_signed_at
    assert signed_at is not None
    assert timezone.localdate(signed_at) == timezone.localdate()


@pytest.mark.usefixtures("partner_school_training")
def test_keeps_her_phone_when_she_gives_none(beneficiary):
    SignUpAsTrainingAmbassador(user=beneficiary, phone="")

    assert User.objects.get(pk=beneficiary.pk).phone == "+33612345678"


@pytest.mark.usefixtures("partner_school_training")
@override_settings(COALITION_TRAINING_AMBASSADOR_RECIPIENTS=["training@example.com"])
def test_tells_the_team_about_her_school_and_welcomes_her(beneficiary, higher_ed_school):
    SignUpAsTrainingAmbassador(user=beneficiary, phone="")

    team_mail, welcome_mail = mail.outbox
    assert team_mail.to == ["training@example.com"]
    assert higher_ed_school.name in team_mail.body
    assert welcome_mail.to == [beneficiary.email]
    assert welcome_mail.subject == "Une dernière étape pour devenir ambassadrice étudiante"


def test_refuses_a_beneficiary_who_does_not_study_at_a_partner_school(beneficiary):
    result = SignUpAsTrainingAmbassador(user=beneficiary, phone="0698765432")

    assert result.failure
    assert result.errors == [
        "L'ambassadorat étudiant est réservé aux étudiantes du supérieur d'un établissement "
        "partenaire."
    ]
    assert not User.objects.get(pk=beneficiary.pk).is_training_ambassador
    assert mail.outbox == []
