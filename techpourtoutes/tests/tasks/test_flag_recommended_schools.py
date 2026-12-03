import pytest

from techpourtoutes.models import School
from techpourtoutes.tasks.flag_recommended_schools import flag_recommended_schools_task

# Eager mode is on for the whole suite (root conftest), so a task runs inline.
pytestmark = pytest.mark.django_db


def test_the_task_flags_the_recommended_schools():
    School(onisep_id="6", name="Université Jean Moulin - Lyon 3").save()

    flag_recommended_schools_task()

    assert School.objects.get(onisep_id="6").recommended
