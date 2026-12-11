from django.core.management.base import BaseCommand

from techpourtoutes.models import Event
from techpourtoutes.services.event.import_school_open_houses import ImportSchoolOpenHouses


class Command(BaseCommand):
    help = "Turn the open houses of the recommended schools into events"

    def add_arguments(self, parser):
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Ignorer quand des journées portes ouvertes sont déjà importées.",
        )

    def handle(self, *args, **options):
        if options["if_empty"] and Event.objects.filter(school__isnull=False).exists():
            self.stdout.write("  Journées portes ouvertes déjà importées, import ignoré.")
            return

        ImportSchoolOpenHouses()
        self.stdout.write(self.style.SUCCESS("  Journées portes ouvertes mises à jour."))
