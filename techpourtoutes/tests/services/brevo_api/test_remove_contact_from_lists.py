from types import SimpleNamespace

import pytest
from brevo.core.api_error import ApiError
from django.test import override_settings

from techpourtoutes.services.brevo_api.remove_contact_from_lists import (
    RemoveBrevoContactFromLists,
)

pytestmark = pytest.mark.django_db


@override_settings(BREVO_API_KEY="test")
def test_remove_brevo_contact_from_lists_leaves_only_those_she_is_in(mock_brevo_client):
    mock_brevo_client.get_contact.return_value = SimpleNamespace(list_ids=[16, 42])

    result = RemoveBrevoContactFromLists(ext_id="abc-123", list_ids={42, 43})

    assert result.success
    mock_brevo_client.remove_contact_from_list.assert_called_once_with(
        ext_id="abc-123", list_id=42
    )


@override_settings(BREVO_API_KEY="test")
def test_remove_brevo_contact_from_lists_does_nothing_when_she_is_in_none(mock_brevo_client):
    mock_brevo_client.get_contact.return_value = SimpleNamespace(list_ids=[16])

    RemoveBrevoContactFromLists(ext_id="abc-123", list_ids={42, 43})

    mock_brevo_client.remove_contact_from_list.assert_not_called()


@override_settings(BREVO_API_KEY="test")
def test_remove_brevo_contact_from_lists_fails_when_brevo_does(mock_brevo_client):
    mock_brevo_client.get_contact.side_effect = ApiError(status_code=503, body={})

    result = RemoveBrevoContactFromLists(ext_id="abc-123", list_ids={42})

    assert result.failed_with_transient_error
    mock_brevo_client.remove_contact_from_list.assert_not_called()
