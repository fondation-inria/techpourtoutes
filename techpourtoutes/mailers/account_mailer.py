from django.conf import settings

from .base_mailer import BaseMailer


class AccountMailer(BaseMailer):
    from_email = "TechPourToutes <agir@techpourtoutes.io>"

    @classmethod
    def deletion_confirmation(cls, *, user):
        pronoun = "ton" if user.is_beneficiary else "votre"
        from_email = (
            "TechPourToutes <bonjour@techpourtoutes.io>" if user.is_beneficiary else cls.from_email
        )
        cls.send_mail(
            subject=f"Confirmation de suppression de {pronoun} compte",
            recipient_list=[user.email],
            context={
                "first_name": user.first_name,
                "is_beneficiary": user.is_beneficiary,
                "has_jobirl_account": user.jobirl_user_id is not None,
            },
            tags=["utilisateur", "suppression du compte"],
            from_email=from_email,
        )

    @classmethod
    def request_jobirl_account_deletion(cls, *, user):
        cls.send_mail(
            subject="Demande de suppression de données personnelles",
            context={"user": user},
            recipient_list=settings.JOBIRL_ACCOUNT_DELETION_RECIPIENTS,
            tags=["interne", "suppression du compte"],
        )

    @classmethod
    def request_latitudes_account_deletion(cls, *, user):
        cls.send_mail(
            subject="Demande de suppression de données personnelles",
            context={"user": user},
            recipient_list=settings.LATITUDE_ACCOUNT_DELETION_RECIPIENTS,
            tags=["interne", "suppression du compte"],
        )
