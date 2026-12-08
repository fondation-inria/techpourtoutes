import pytest

from techpourtoutes.models import Formation, FormationAction, School
from techpourtoutes.services.school.flag_recommended_schools import FlagRecommendedSchools

pytestmark = pytest.mark.django_db

# Read off the committed lists.
LISTED_SCHOOL = "1967"
LISTED_FORMATION = "8967"
UNLISTED_SCHOOL = "13362"


@pytest.fixture
def listed_school(db):
    school = School(
        onisep_id=LISTED_SCHOOL,
        name="École nationale supérieure d'arts et métiers - campus Arts et Métiers de Paris",
    )
    school.save()
    return school


@pytest.fixture
def unlisted_school(db):
    school = School(onisep_id=UNLISTED_SCHOOL, name="Lycée sans lien")
    school.save()
    return school


def test_a_listed_school_is_flagged(listed_school, unlisted_school):
    result = FlagRecommendedSchools()

    assert result.success
    assert list(School.objects.filter(recommended=True)) == [listed_school]


def test_a_school_teaching_a_listed_formation_is_flagged(unlisted_school):
    formation = Formation(onisep_id=LISTED_FORMATION, name="DU assistant intégrateur web")
    formation.save()
    FormationAction(onisep_id="148707", formation=formation, school=unlisted_school).save()

    FlagRecommendedSchools()

    assert School.objects.get(onisep_id=UNLISTED_SCHOOL).recommended


def test_a_school_teaching_only_unlisted_formations_is_not_flagged(unlisted_school):
    formation = Formation(onisep_id="7118", name="Bac CIEL", acronym="CIEL")
    formation.save()
    FormationAction(onisep_id="1", formation=formation, school=unlisted_school).save()

    FlagRecommendedSchools()

    assert not School.objects.get(onisep_id=UNLISTED_SCHOOL).recommended


def test_a_school_out_of_both_lists_loses_a_stale_flag(unlisted_school):
    School.objects.filter(onisep_id=UNLISTED_SCHOOL).update(recommended=True)

    FlagRecommendedSchools()

    assert not School.objects.get(onisep_id=UNLISTED_SCHOOL).recommended
