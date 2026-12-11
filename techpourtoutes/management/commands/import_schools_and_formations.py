from celery import chain
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from techpourtoutes.tasks import (
    flag_recommended_schools_task,
    flag_training_ambassador_schools_task,
    import_carif_oref_formations_task,
    import_onisep_formation_actions_task,
    import_onisep_formations_task,
    import_onisep_schools_task,
    import_school_open_houses_task,
)

# Order matters, each step reading what the previous ones wrote: the Onisep actions link the
# schools to the formations, the Carif-Oref catalogue adds its own links between them, the
# ambassadrice flag needs the schools, the recommendation flag reads every link, and the open
# houses are only imported for the recommended schools.
STEPS = [
    "import_onisep_schools",
    "import_onisep_formations",
    "import_onisep_formation_actions",
    "import_carif_oref_formations",
    "flag_training_ambassador_schools",
    "flag_recommended_schools",
    "import_school_open_houses",
]
# `--sample` means "stay offline", and this step has no committed sample to read instead.
ONLINE_ONLY_STEP = "import_carif_oref_formations"

# Neither the flagging steps nor the open houses download anything, and the Carif-Oref catalogue
# has no committed sample either, so none of these take a --sample counterpart.
STEPS_WITHOUT_SAMPLE = {
    "flag_training_ambassador_schools",
    "flag_recommended_schools",
    "import_school_open_houses",
    ONLINE_ONLY_STEP,
}


class Command(BaseCommand):
    help = "Run every Onisep import in order"

    def add_arguments(self, parser):
        parser.add_argument(
            "--sample",
            action="store_true",
            help="Importer les échantillons commités au lieu d'interroger Onisep.",
        )
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Ignorer l'import si la table contient déjà des lignes.",
        )
        parser.add_argument(
            # `async` is a Python keyword, so it cannot be the option's destination.
            "--async",
            dest="async_",
            action="store_true",
            help="Déléguer l'import au worker, qui rejouera les pannes passagères d'Onisep.",
        )

    def handle(self, *args, **options):
        if not options["async_"]:
            self._import_now(options)
            return
        if options["if_empty"]:
            raise CommandError("  --if-empty ne s'applique pas à l'import asynchrone.")
        self._enqueue(sample=options["sample"])

    def _import_now(self, options):
        for step in self._steps(sample=options["sample"]):
            self.stdout.write(f"{step}…")
            call_command(step, **self._options_for(step, options))

    def _enqueue(self, *, sample):
        """A chain, not a group: every step needs the previous one, and retrying one step
        must not re-download the 110 MB the others already fetched."""
        tasks = [
            import_onisep_schools_task.si(sample=sample),
            import_onisep_formations_task.si(sample=sample),
            import_onisep_formation_actions_task.si(sample=sample),
            *([] if sample else [import_carif_oref_formations_task.si()]),
            flag_training_ambassador_schools_task.si(),
            flag_recommended_schools_task.si(),
            import_school_open_houses_task.si(),
        ]
        chain(*tasks).delay()
        self.stdout.write(self.style.SUCCESS("  Import enfilé sur le worker."))

    def _steps(self, *, sample):
        """A sampled run stays offline, so it leaves out the step that cannot."""
        if not sample:
            return STEPS
        return [step for step in STEPS if step != ONLINE_ONLY_STEP]

    def _options_for(self, step, options):
        """Only the Onisep imports have a sample counterpart; the flagging steps work off
        whatever is already in the database either way."""
        step_options = {"if_empty": options["if_empty"]}
        if step not in STEPS_WITHOUT_SAMPLE:
            step_options["sample"] = options["sample"]
        return step_options
