from datetime import timedelta

import pytest
from django.utils import timezone

from techpourtoutes.models import Event, School
from techpourtoutes.tasks.import_school_open_houses import import_school_open_houses_task

# Eager mode is on for the whole suite (root conftest), so a task runs inline.
pytestmark = pytest.mark.django_db


def test_the_task_imports_the_open_houses():
    School(
        onisep_id="14008",
        name="Ensimag",
        address="681 rue de la Passerelle",
        postal_code="38402",
        longitude=5.76804,
        latitude=45.1935,
        recommended=True,
        open_house_label=f"le {timezone.localdate() + timedelta(days=30):%d/%m/%Y}",
    ).save()

    import_school_open_houses_task()

    assert Event.objects.filter(school__onisep_id="14008").exists()
