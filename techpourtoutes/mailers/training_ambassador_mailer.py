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
            },
            tags=["utilisateur", "coalition", "ambassadrice étudiante", "mail de bienvenue"],
        )
