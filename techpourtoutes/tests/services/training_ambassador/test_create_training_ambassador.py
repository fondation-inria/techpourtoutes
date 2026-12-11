from unittest.mock import patch

import pytest
from django.core import mail
from django.test import override_settings

from techpourtoutes.forms import TrainingAmbassadorStudiesForm
from techpourtoutes.models import Level, TrainingAmbassador, User
from techpourtoutes.services.training_ambassador.create_training_ambassador import (
    CreateTrainingAmbassador,
)
from techpourtoutes.tasks import send_beneficiary_welcome_email_task
from techpourtoutes.tests.birth_dates import birth_date_for_age
from techpourtoutes.utils.school_year import current_school_year_start_date

pytestmark = pytest.mark.django_db


def _identity(**overrides):
    return {
        "email": "lina@example.com",
        "civility": User.Civility.MADAME,
        "first_name": "Lina",
        "last_name": "Bernard",
        "newsletter_consent": True,
        **overrides,
    }


@pytest.fixture
def studies_form(higher_ed_school, higher_ed_formation):
    def build(age=20, **overrides):
        form = TrainingAmbassadorStudiesForm(
            data={
                "birth_date": birth_date_for_age(age).isoformat(),
                "level": Level.BAC_3,
                "school_id": str(higher_ed_school.pk),
                "school_label": higher_ed_school.display_label,
                "formation_id": str(higher_ed_formation.pk),
                "formation_label": higher_ed_formation.name,
                "phone": "0698765432",
                **overrides,
            }
        )
        assert form.is_valid(), form.errors
        return form

    return build


def _create(studies_form, **identity):
    with patch.object(send_beneficiary_welcome_email_task, "apply_async") as apply_async:
        result = CreateTrainingAmbassador(
            identity=_identity(**identity), studies_form=studies_form
        )
    result.apply_async = apply_async
    return result


def test_creates_a_training_ambassador_who_adheres_to_the_manifesto(studies_form):
    result = _create(studies_form())

    assert result.success
    ambassador = TrainingAmbassador.objects.get(email="lina@example.com")
    assert result.training_ambassador == ambassador
    assert (ambassador.first_name, ambassador.last_name) == ("Lina", "Bernard")
    assert ambassador.civility == User.Civility.MADAME
    assert ambassador.birth_date == birth_date_for_age(20)
    assert ambassador.phone == "+33698765432"
    assert ambassador.brevo_sync_enabled
    assert ambassador.manifesto_signed_at is not None
    assert not ambassador.has_usable_password()


def test_saves_her_training_of_the_current_school_year(
    studies_form, higher_ed_school, higher_ed_formation
):
    result = _create(studies_form())

    training = result.training_ambassador.training_experiences.get()
    assert (training.school, training.formation) == (higher_ed_school, higher_ed_formation)
    assert training.start_date == current_school_year_start_date()


@override_settings(COALITION_TRAINING_AMBASSADOR_RECIPIENTS=["training@example.com"])
def test_mails_her_login_code_tells_the_team_and_welcomes_her(studies_form, higher_ed_school):
    _create(studies_form())

    code_mail, team_mail, welcome_mail = mail.outbox
    assert code_mail.to == ["lina@example.com"]
    assert code_mail.subject == "Ton code de connexion à TechPourToutes"
    assert team_mail.to == ["training@example.com"]
    assert higher_ed_school.name in team_mail.body
    assert welcome_mail.subject == "Une dernière étape pour devenir ambassadrice étudiante"


def test_a_girl_under_26_also_joins_the_club_and_is_welcomed_to_it(studies_form):
    result = _create(studies_form(age=25))

    assert result.training_ambassador.is_beneficiary
    result.apply_async.assert_called_once_with(
        kwargs={"beneficiary_pk": str(result.training_ambassador.pk)}, countdown=5 * 60
    )


@pytest.mark.parametrize(
    ("age", "civility"), [(26, User.Civility.MADAME), (20, User.Civility.MONSIEUR)]
)
def test_anyone_else_is_only_a_training_ambassador(studies_form, age, civility):
    result = _create(studies_form(age=age), civility=civility)

    assert not result.training_ambassador.is_beneficiary
    result.apply_async.assert_not_called()


def test_reports_a_formation_missing_from_the_catalogue(studies_form):
    _create(studies_form(formation_id="", formation_label="Licence IA", formation_not_found="on"))

    report = next(msg for msg in mail.outbox if msg.to == ["perfectible@techpourtoutes.io"])
    assert "Licence IA" in report.body
