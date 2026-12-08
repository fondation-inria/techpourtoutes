from .base_mailer import BaseMailer


class AuthMailer(BaseMailer):
    @classmethod
    def login_code(cls, *, user, code):
        pronoun = "Ton" if user.is_beneficiary else "Votre"
        cls.send_mail(
            subject=f"{pronoun} code de connexion à TechPourToutes",
            recipient_list=[user.email],
            context={"user": user, "code": code, "is_beneficiary": user.is_beneficiary},
            tags=["utilisateur", "mail de connexion"],
        )

    @classmethod
    def change_email(cls, *, user, code, new_email=None):
        cls.send_mail(
            subject="Confirmez le changement de votre adresse mail",
            recipient_list=[new_email or user.email],
            context={"user": user, "code": code},
            tags=["utilisateur", "changement d'adresse mail"],
        )
