import pytest
from django.core import mail
from django.test import override_settings

from techpourtoutes.mailers import TrainingAmbassadorMailer

pytestmark = pytest.mark.django_db


def test_welcome_tells_her_the_last_step(training_ambassador):
    TrainingAmbassadorMailer.welcome(training_ambassador=training_ambassador)

    message = mail.outbox[0]
    assert message.to == [training_ambassador.email]
    assert message.subject == "Une dernière étape pour devenir ambassadrice étudiante"
    assert "Bonjour Lina" in message.body
    assert "webinaire" in message.alternatives[0][0]


@override_settings(TRAINING_AMBASSADOR_WEBINAR_URL="https://webinar.example.test/")
def test_welcome_links_to_the_webinar(training_ambassador):
    TrainingAmbassadorMailer.welcome(training_ambassador=training_ambassador)

    message = mail.outbox[0]
    assert "https://webinar.example.test/" in message.body
    assert 'href="https://webinar.example.test/"' in message.alternatives[0][0]


def test_welcome_speaks_to_her_as_to_the_coalition(training_ambassador):
    TrainingAmbassadorMailer.welcome(training_ambassador=training_ambassador)

    assert "Un grand merci de votre intérêt" in mail.outbox[0].body
    assert "votre intérêt" in mail.outbox[0].alternatives[0][0]


def test_welcome_speaks_to_a_beneficiary_as_to_one(training_ambassador):
    training_ambassador.is_beneficiary = True

    TrainingAmbassadorMailer.welcome(training_ambassador=training_ambassador)

    assert "Un grand merci de ton intérêt" in mail.outbox[0].body
    assert "ton intérêt" in mail.outbox[0].alternatives[0][0]


@pytest.mark.parametrize("is_beneficiary", [True, False])
@override_settings(SITE_URL="https://example.test")
def test_approved_tells_her_she_is_now_one_and_where_to_find_the_others(
    training_ambassador, is_beneficiary
):
    training_ambassador.is_beneficiary = is_beneficiary

    TrainingAmbassadorMailer.approved(training_ambassador=training_ambassador)

    message = mail.outbox[0]
    assert message.to == [training_ambassador.email]
    assert message.subject == (
        "Tu es désormais ambassadrice étudiante"
        if is_beneficiary
        else "Vous êtes désormais ambassadrice étudiante"
    )
    assert "Bonjour Lina" in message.body
    next_step = (
        "rends-toi sur ton compte pour rejoindre le serveur Discord"
        if is_beneficiary
        else "rendez-vous sur votre compte pour rejoindre le serveur Discord"
    )
    assert next_step in message.body
    assert next_step in message.alternatives[0][0]
    account_url = "https://example.test/mon-compte/"
    assert account_url in message.body
    assert account_url in message.alternatives[0][0]


@pytest.mark.parametrize("is_beneficiary", [True, False])
def test_rejected_tells_her_it_was_not_retained_and_how_to_apply_again(
    training_ambassador, is_beneficiary
):
    training_ambassador.is_beneficiary = is_beneficiary

    TrainingAmbassadorMailer.rejected(training_ambassador=training_ambassador)

    message = mail.outbox[0]
    assert message.to == [training_ambassador.email]
    assert message.subject == (
        "Ta demande pour devenir ambassadrice étudiante"
        if is_beneficiary
        else "Votre demande pour devenir ambassadrice étudiante"
    )
    assert "n'a pas été retenue" in message.body
    assert "n'a pas été retenue" in message.alternatives[0][0]
    apply_again = (
        "Tu peux re-postuler en te connectant à ton compte."
        if is_beneficiary
        else "Vous pouvez re-postuler en vous connectant à votre compte."
    )
    assert apply_again in message.body
    assert apply_again in message.alternatives[0][0]
