import pytest
from django.core import mail

from techpourtoutes.mailers import TrainingAmbassadorMailer

pytestmark = pytest.mark.django_db


def test_welcome_tells_her_the_last_step(training_ambassador):
    TrainingAmbassadorMailer.welcome(training_ambassador=training_ambassador)

    message = mail.outbox[0]
    assert message.to == [training_ambassador.email]
    assert message.subject == "Une dernière étape pour devenir ambassadrice étudiante"
    assert "Bonjour Lina" in message.body
    assert "webinaire" in message.alternatives[0][0]


def test_welcome_speaks_to_her_as_to_the_coalition(training_ambassador):
    TrainingAmbassadorMailer.welcome(training_ambassador=training_ambassador)

    assert "Un grand merci de votre intérêt" in mail.outbox[0].body
    assert "votre intérêt" in mail.outbox[0].alternatives[0][0]


def test_welcome_speaks_to_a_beneficiary_as_to_one(training_ambassador):
    training_ambassador.is_beneficiary = True

    TrainingAmbassadorMailer.welcome(training_ambassador=training_ambassador)

    assert "Un grand merci de ton intérêt" in mail.outbox[0].body
    assert "ton intérêt" in mail.outbox[0].alternatives[0][0]
