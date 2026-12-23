from unittest.mock import patch

import pytest
from brevo.core.api_error import ApiError

from techpourtoutes.services.brevo_api.fetch_contact import FetchBrevoContact


@pytest.fixture
def mock_brevo_client():
    with patch("techpourtoutes.services.brevo_api.base_service.BrevoClient") as mock:
        yield mock.return_value


def test_fetch_brevo_contact_exposes_the_contact(mock_brevo_client):
    result = FetchBrevoContact(identifier="ada@example.com", identifier_type="email_id")

    assert result.contact is mock_brevo_client.get_contact.return_value
    mock_brevo_client.get_contact.assert_called_once_with(
        identifier="ada@example.com", identifier_type="email_id"
    )


def test_fetch_brevo_contact_finds_none_when_brevo_does_not_know_her(mock_brevo_client):
    mock_brevo_client.get_contact.side_effect = ApiError(status_code=404, body={})

    result = FetchBrevoContact(identifier="ada@example.com", identifier_type="email_id")

    assert result.success
    assert result.contact is None


def test_fetch_brevo_contact_fails_when_brevo_does_not_answer(mock_brevo_client):
    mock_brevo_client.get_contact.side_effect = ApiError(status_code=503, body={})

    assert FetchBrevoContact(identifier="ada@example.com").failed_with_transient_error
