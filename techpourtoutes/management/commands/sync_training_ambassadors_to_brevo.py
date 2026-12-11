from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ...models import TrainingAmbassador
from ...tasks.upsert_brevo_contact import upsert_brevo_contact_task


class Command(BaseCommand):
    help = (
        "Synchronise dans Brevo les ambassadrices étudiantes inscrites à la newsletter, ce qui "
        "les retire de la liste pro où la migration 0091 les a laissées. À lancer une fois "
        "après son déploiement."
    )

    def handle(self, *args, **options):
        if not settings.BREVO_SYNC_ENABLED:
            raise CommandError("La synchronisation Brevo est désactivée (BREVO_SYNC_ENABLED).")
        # Without her list, an account holding no other role is never synced at all.
        if not settings.BREVO_TRAINING_AMBASSADOR_LIST_ID:
            raise CommandError("BREVO_TRAINING_AMBASSADOR_LIST_ID n'est pas défini.")
        ambassadors = TrainingAmbassador.objects.filter(brevo_sync_enabled=True)
        for pk in ambassadors.values_list("pk", flat=True):
            upsert_brevo_contact_task.delay(instance_pk=str(pk), model_label="techpourtoutes.User")
        self.stdout.write(f"{ambassadors.count()} ambassadrice(s) à synchroniser.")
