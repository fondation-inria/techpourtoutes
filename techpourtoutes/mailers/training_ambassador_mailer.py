from django.conf import settings
from django.urls import reverse

from .base_mailer import BaseMailer


class TrainingAmbassadorMailer(BaseMailer):
    from_email = "TechPourToutes <agir@techpourtoutes.io>"

    @classmethod
    def welcome(cls, *, training_ambassador):
        cls.send_mail(
            subject="Une dernière étape pour devenir ambassadrice étudiante",
            recipient_list=[training_ambassador.email],
            context={
                "training_ambassador": training_ambassador,
                "is_beneficiary": training_ambassador.is_beneficiary,
                "webinar_url": settings.TRAINING_AMBASSADOR_WEBINAR_URL,
            },
            tags=["utilisateur", "coalition", "ambassadrice étudiante", "mail de bienvenue"],
        )

    @classmethod
    def approved(cls, *, training_ambassador):
        cls.send_mail(
            subject=(
                "Tu es désormais ambassadrice étudiante"
                if training_ambassador.is_beneficiary
                else "Vous êtes désormais ambassadrice étudiante"
            ),
            recipient_list=[training_ambassador.email],
            context={
                "training_ambassador": training_ambassador,
                "is_beneficiary": training_ambassador.is_beneficiary,
                "account_url": f"{settings.SITE_URL}{reverse('show_account')}",
            },
            tags=["utilisateur", "coalition", "ambassadrice étudiante", "demande validée"],
        )

    @classmethod
    def rejected(cls, *, training_ambassador):
        cls.send_mail(
            subject=(
                "Ta demande pour devenir ambassadrice étudiante"
                if training_ambassador.is_beneficiary
                else "Votre demande pour devenir ambassadrice étudiante"
            ),
            recipient_list=[training_ambassador.email],
            context={
                "training_ambassador": training_ambassador,
                "is_beneficiary": training_ambassador.is_beneficiary,
            },
            tags=["utilisateur", "coalition", "ambassadrice étudiante", "demande refusée"],
        )
