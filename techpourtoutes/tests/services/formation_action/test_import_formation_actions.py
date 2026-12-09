from unittest.mock import MagicMock, patch

import pytest

from techpourtoutes.models import Formation, FormationAction, School
from techpourtoutes.services.base import ErrorKind
from techpourtoutes.services.formation.import_formations import ImportFormations
from techpourtoutes.services.formation_action.import_formation_actions import (
    ImportFormationActions,
)
from techpourtoutes.services.school.import_schools import ImportSchools

pytestmark = pytest.mark.django_db

FETCH = (
    "techpourtoutes.services.formation_action.import_formation_actions.FetchOnisepFormationActions"
)


def dataset_url(dataset_id):
    return f"https://data.onisep.fr/api/v1/downloads/{dataset_id}/{dataset_id}.json"


@pytest.fixture
def both_ends(db):
    """Actions need their formation and their établissement in place beforehand."""
    ImportSchools(sample=True)
    ImportFormations(sample=True)


def test_the_samples_are_read_without_touching_the_network(both_ends):
    with patch(FETCH) as fetch:
        result = ImportFormationActions(sample=True)

    fetch.assert_not_called()
    assert result.success
    assert FormationAction.objects.count() == 200


def test_a_single_scope_imports_half_of_them(both_ends):
    ImportFormationActions(scope="lycee", sample=True)

    assert FormationAction.objects.count() == 100


def test_a_single_scope_flags_the_linked_formations(both_ends):
    ImportFormationActions(scope="lycee", sample=True)

    linked_formations = Formation.objects.filter(actions__isnull=False).distinct()
    assert linked_formations.exists()
    assert not linked_formations.filter(secondary=False).exists()


def test_without_a_sample_each_scope_is_downloaded(both_ends, httpx_mock, formation_action_record):
    formation = Formation.objects.first()
    lycee = School.objects.filter(secondary=True).first()
    superieur = School.objects.filter(higher_ed=True).first()
    httpx_mock.add_response(
        url=dataset_url("605340ddc19a9"),
        json=[
            formation_action_record(
                onisep_id="1", formation_id=formation.onisep_id, school_id=lycee.onisep_id
            )
        ],
    )
    httpx_mock.add_response(
        url=dataset_url("605344579a7d7"),
        json=[
            formation_action_record(
                onisep_id="2", formation_id=formation.onisep_id, school_id=superieur.onisep_id
            )
        ],
    )

    result = ImportFormationActions()

    assert result.success
    assert set(FormationAction.objects.values_list("onisep_id", "school")) == {
        ("1", lycee.pk),
        ("2", superieur.pk),
    }


def test_a_link_the_feed_no_longer_carries_is_left_alone(both_ends, httpx_mock):
    """Nothing prunes anymore: a link outlives the feed row it came from."""
    FormationAction(
        onisep_id="obsolete",
        formation=Formation.objects.first(),
        school=School.objects.first(),
    ).save()
    httpx_mock.add_response(url=dataset_url("605340ddc19a9"), json=[])

    ImportFormationActions(scope="lycee")

    assert FormationAction.objects.filter(onisep_id="obsolete").exists()


def test_a_failed_download_carries_its_message_up(both_ends):
    with patch(FETCH) as fetch:
        fetch.return_value = MagicMock(
            failure=True, errors=["Onisep injoignable"], error_kind=ErrorKind.TRANSIENT
        )
        result = ImportFormationActions(scope="lycee")

    assert result.failure
    assert result.errors == ["Onisep injoignable"]
    assert FormationAction.objects.count() == 0


def test_a_transient_download_failure_stays_transient_one_layer_up(both_ends):
    """The task decides whether to retry, and it only ever sees the import service."""
    with patch(FETCH) as fetch:
        fetch.return_value = MagicMock(
            failure=True, errors=["Onisep indisponible"], error_kind=ErrorKind.TRANSIENT
        )
        result = ImportFormationActions(scope="lycee")

    assert result.error_kind is ErrorKind.TRANSIENT


def test_a_permanent_download_failure_is_not_worth_retrying(both_ends):
    with patch(FETCH) as fetch:
        fetch.return_value = MagicMock(
            failure=True, errors=["Introuvable"], error_kind=ErrorKind.PERMANENT
        )
        result = ImportFormationActions(scope="lycee")

    assert result.error_kind is ErrorKind.PERMANENT
