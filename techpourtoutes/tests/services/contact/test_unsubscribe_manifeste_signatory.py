from types import SimpleNamespace
from unittest.mock import patch

import pytest
from brevo.core.api_error import ApiError

from techpourtoutes.models import User
from techpourtoutes.services.contact.unsubscribe_manifeste_signatory import (
    UnsubscribeManifesteSignatory,
)

pytestmark = pytest.mark.django_db

EMAIL = "manon@example.com"


@pytest.fixture
def mock_brevo_client():
    with patch("techpourtoutes.services.brevo_api.base_service.BrevoClient") as mock:
        yield mock.return_value


def test_unsubscribe_manifeste_signatory_takes_her_out_of_the_list(mock_brevo_client):
    mock_brevo_client.get_contact.return_value = SimpleNamespace(list_ids=[16, 18])

    result = UnsubscribeManifesteSignatory(email=EMAIL)

    assert result.success
    mock_brevo_client.get_contact.assert_called_once_with(
        identifier=EMAIL, identifier_type="email_id"
    )
    mock_brevo_client.remove_contact_from_list.assert_called_once_with(email=EMAIL, list_id=16)
    mock_brevo_client.delete_contact.assert_not_called()


def test_unsubscribe_manifeste_signatory_deletes_a_contact_no_other_list_holds(mock_brevo_client):
    mock_brevo_client.get_contact.return_value = SimpleNamespace(list_ids=[16])

    UnsubscribeManifesteSignatory(email=EMAIL)

    mock_brevo_client.delete_contact.assert_called_once_with(email=EMAIL)


def test_unsubscribe_manifeste_signatory_accepts_an_address_brevo_does_not_know(
    mock_brevo_client,
):
    mock_brevo_client.get_contact.side_effect = ApiError(status_code=404, body={})

    assert UnsubscribeManifesteSignatory(email=EMAIL).success


def test_unsubscribe_manifeste_signatory_fails_when_brevo_does(mock_brevo_client):
    mock_brevo_client.get_contact.side_effect = ApiError(status_code=503, body={})

    assert UnsubscribeManifesteSignatory(email=EMAIL).failed_with_transient_error


def test_unsubscribe_manifeste_signatory_skips_without_list(settings, mock_brevo_client):
    settings.BREVO_MANIFESTE_LIST_ID = 0

    assert UnsubscribeManifesteSignatory(email=EMAIL).success
    mock_brevo_client.get_contact.assert_not_called()


@pytest.mark.parametrize(("subscribed", "synced"), [(True, 1), (False, 0)])
def test_unsubscribe_manifeste_signatory_updates_the_types_of_a_subscribed_account(
    mock_brevo_client, pro, subscribed, synced
):
    """Her contact stays for her role: it must no longer say she signed."""
    User.objects.filter(pk=pro.pk).update(brevo_sync_enabled=subscribed)
    mock_brevo_client.get_contact.return_value = SimpleNamespace(
        list_ids=[16, 42], attributes=SimpleNamespace()
    )

    UnsubscribeManifesteSignatory(email=pro.email)

    assert mock_brevo_client.upsert_contact.call_count == synced
