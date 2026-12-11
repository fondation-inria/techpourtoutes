from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.utils import timezone

from techpourtoutes.models import Event, School

pytestmark = pytest.mark.django_db

SERVICE = "techpourtoutes.management.commands.import_school_open_houses.ImportSchoolOpenHouses"


@pytest.fixture
def recommended_school(db):
    school = School(
        onisep_id="14008",
        name="Ensimag",
        address="681 rue de la Passerelle",
        postal_code="38402",
        longitude=5.76804,
        latitude=45.1935,
        recommended=True,
        open_house_label=f"le {timezone.localdate() + timedelta(days=30):%d/%m/%Y}",
    )
    school.save()
    return school


def test_the_command_imports_the_open_houses(recommended_school):
    call_command("import_school_open_houses")

    assert Event.objects.filter(school=recommended_school).exists()


def test_if_empty_skips_when_open_houses_are_already_imported(recommended_school):
    call_command("import_school_open_houses")

    with patch(SERVICE) as service:
        call_command("import_school_open_houses", if_empty=True)

    service.assert_not_called()
