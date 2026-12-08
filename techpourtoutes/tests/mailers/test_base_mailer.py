import pytest
from django.core import mail
from django.test import override_settings

from techpourtoutes.mailers import AuthMailer
from techpourtoutes.mailers.base_mailer import BaseMailer


@pytest.mark.django_db
@override_settings(
    EMAIL_SUBJECT_PREFIX="[staging] ",
)
def test_send_mail_prefixes_the_subject_outside_production(pro):
    AuthMailer.login_code(user=pro, code="123456")

    assert mail.outbox[0].subject == "[staging] Votre code de connexion à TechPourToutes"


@pytest.mark.django_db
@override_settings(
    EMAIL_SUBJECT_PREFIX="",
)
def test_send_mail_leaves_the_subject_untouched_in_production(pro):
    AuthMailer.login_code(user=pro, code="123456")

    assert mail.outbox[0].subject == "Votre code de connexion à TechPourToutes"


def test_template_path_gives_each_mailer_one_folder_named_in_snake_case():
    class LegalRepresentativeMailer(BaseMailer):
        pass

    assert (
        LegalRepresentativeMailer._template_path("welcome", "txt")
        == "emails/legal_representative/welcome.txt"
    )
