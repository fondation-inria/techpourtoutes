from django.apps import AppConfig


class TechpourtoutesConfig(AppConfig):
    name = "techpourtoutes"

    def ready(self):
        from .models import Beneficiary, Pro, TrainingAmbassador, User
        from .signals import (
            connect_brevo_sync,
            connect_lost_task_reporting,
            connect_manifeste_signature_removal,
            connect_manifeste_unsubscription,
            connect_mentoring_to_legal_representative_authorization,
            connect_staff_flag_sync,
            connect_updated_at_triggers,
        )

        for account_model in (User, Beneficiary, Pro, TrainingAmbassador):
            connect_brevo_sync(account_model)
            connect_manifeste_signature_removal(account_model)
        connect_manifeste_unsubscription()
        connect_staff_flag_sync(User)
        connect_mentoring_to_legal_representative_authorization()
        connect_updated_at_triggers(self)
        connect_lost_task_reporting()
