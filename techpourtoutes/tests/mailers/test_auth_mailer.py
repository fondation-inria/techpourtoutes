import pytest
from django.core import mail

from techpourtoutes.mailers import AuthMailer


@pytest.mark.django_db
def test_login_send_code_sends_email_to_user(pro):
    AuthMailer.login_code(user=pro, code="123456")

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [pro.email]
    assert message.subject == "Votre code de connexion à TechPourToutes"


@pytest.mark.django_db
def test_login_send_code_body_contains_the_code(pro):
    AuthMailer.login_code(user=pro, code="123456")

    assert "123456" in mail.outbox[0].body


@pytest.mark.django_db
def test_login_code_attaches_its_brevo_tags(pro):
    AuthMailer.login_code(user=pro, code="123456")

    assert mail.outbox[0].tags == ["utilisateur", "mail de connexion"]


@pytest.mark.django_db
def test_login_code_speaks_to_a_training_ambassador_as_to_the_coalition(training_ambassador):
    AuthMailer.login_code(user=training_ambassador, code="123456")

    assert mail.outbox[0].subject == "Votre code de connexion à TechPourToutes"
    assert "voici votre code" in mail.outbox[0].body


@pytest.mark.django_db
def test_login_code_speaks_to_a_training_ambassador_who_is_a_beneficiary_as_to_one(
    training_ambassador,
):
    training_ambassador.is_beneficiary = True
    training_ambassador.save()

    AuthMailer.login_code(user=training_ambassador, code="123456")

    assert mail.outbox[0].subject == "Ton code de connexion à TechPourToutes"
