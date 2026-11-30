from celery import shared_task

from techpourtoutes.services.event.import_school_open_houses import ImportSchoolOpenHouses


@shared_task
def import_school_open_houses_task():
    result = ImportSchoolOpenHouses()
    if result.failure:
        raise RuntimeError(", ".join(result.errors))
