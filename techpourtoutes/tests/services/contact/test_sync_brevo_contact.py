from types import SimpleNamespace
from unittest.mock import patch

import pytest
from brevo.core.api_error import ApiError
from django.test import override_settings

from techpourtoutes.models import User
from techpourtoutes.services.base import ErrorKind
from techpourtoutes.services.contact.sync_brevo_contact import SyncBrevoContact


@pytest.fixture
def mock_brevo_client():
    with patch("techpourtoutes.services.brevo_api.base_service.BrevoClient") as mock:
        yield mock.return_value


@pytest.mark.django_db
@override_settings(BREVO_PRO_LIST_ID=42, BREVO_API_KEY="test")
def test_sync_brevo_contact_calls_client_upsert(pro, mock_brevo_client):
    result = SyncBrevoContact(instance=pro)

    assert result.success
    mock_brevo_client.upsert_contact.assert_called_once()
    call_kwargs = mock_brevo_client.upsert_contact.call_args.kwargs
    assert call_kwargs["ext_id"] == str(pro.pk)
    assert call_kwargs["list_ids"] == [42]
    assert call_kwargs["attributes"]["EMAIL"] == "alice@example.com"


@pytest.mark.django_db
@override_settings(BREVO_API_KEY="test")
def test_sync_brevo_contact_skips_when_no_mapping(db, mock_brevo_client):
    user = User.objects.create_user(
        username="bare@x.fr", email="bare@x.fr", first_name="Bare", last_name="User"
    )

    result = SyncBrevoContact(instance=user)

    assert result.success
    mock_brevo_client.upsert_contact.assert_not_called()


@pytest.mark.django_db
@override_settings(BREVO_PRO_LIST_ID=42, BREVO_API_KEY="test")
@pytest.mark.parametrize(
    "message",
    [
        "Unable to create contact, SMS is already associated with another Contact",
        "Unable to update contact, SMS or EXT_ID are already associated with another Contact",
    ],
)
def test_sync_brevo_contact_retries_without_sms_on_conflict(pro, mock_brevo_client, message):
    mock_brevo_client.upsert_contact.side_effect = [
        ApiError(status_code=400, body={"message": message}),
        None,
    ]

    result = SyncBrevoContact(instance=pro)

    assert result.success
    assert mock_brevo_client.upsert_contact.call_count == 2
    second_call_attrs = mock_brevo_client.upsert_contact.call_args_list[1].kwargs["attributes"]
    assert "SMS" not in second_call_attrs


@pytest.mark.django_db
@override_settings(BREVO_PRO_LIST_ID=42, BREVO_API_KEY="test")
def test_sync_brevo_contact_fails_on_non_sms_api_error(pro, mock_brevo_client):
    mock_brevo_client.upsert_contact.side_effect = ApiError(
        status_code=500, body={"message": "server error"}
    )

    result = SyncBrevoContact(instance=pro)

    assert result.failure
    assert result.error_kind is ErrorKind.TRANSIENT


@pytest.mark.django_db
@override_settings(
    BREVO_PRO_LIST_ID=42, BREVO_TRAINING_AMBASSADOR_LIST_ID=77, BREVO_MANIFESTE_LIST_ID=16
)
def test_sync_brevo_contact_takes_her_out_of_the_list_of_a_role_she_left(
    training_ambassador, mock_brevo_client
):
    mock_brevo_client.get_contact.return_value.list_ids = [16, 42, 77]

    result = SyncBrevoContact(instance=training_ambassador)

    assert result.success
    assert mock_brevo_client.upsert_contact.call_args.kwargs["list_ids"] == [77]
    mock_brevo_client.remove_contact_from_list.assert_called_once_with(
        ext_id=str(training_ambassador.pk), list_id=42
    )


@pytest.mark.django_db
@override_settings(BREVO_PRO_LIST_ID=42, BREVO_TRAINING_AMBASSADOR_LIST_ID=77)
def test_sync_brevo_contact_leaves_her_lists_alone_when_she_left_no_role(pro, mock_brevo_client):
    mock_brevo_client.get_contact.return_value.list_ids = [16, 42]

    SyncBrevoContact(instance=pro)

    mock_brevo_client.remove_contact_from_list.assert_not_called()


@pytest.mark.django_db
@override_settings(
    BREVO_PRO_LIST_ID=42, BREVO_BENEFICIARY_LIST_ID=43, BREVO_TRAINING_AMBASSADOR_LIST_ID=77
)
def test_sync_brevo_contact_puts_an_account_with_two_roles_in_both_lists(
    training_ambassador, mock_brevo_client
):
    training_ambassador.is_beneficiary = True
    training_ambassador.save()
    mock_brevo_client.get_contact.return_value.list_ids = [43, 77]

    SyncBrevoContact(instance=training_ambassador)

    assert mock_brevo_client.upsert_contact.call_args.kwargs["list_ids"] == [43, 77]
    mock_brevo_client.remove_contact_from_list.assert_not_called()


def _contact_on_file():
    return SimpleNamespace(
        list_ids=[], attributes=SimpleNamespace(TYPES_DE_CONTACT=["Prospect mécène TPT"])
    )


def _types_sent(client):
    return client.upsert_contact.call_args.kwargs["attributes"]["TYPES_DE_CONTACT"]


@pytest.mark.django_db
def test_sync_brevo_contact_keeps_the_types_set_by_hand(pro, mock_brevo_client):
    mock_brevo_client.get_contact.return_value = _contact_on_file()

    SyncBrevoContact(instance=pro)

    assert _types_sent(mock_brevo_client) == ["Prospect mécène TPT", "Coalition TPT"]


@pytest.mark.django_db
def test_sync_brevo_contact_finds_by_email_a_contact_the_team_added(pro, mock_brevo_client):
    """She had no account yet: her contact does not carry its id."""

    def get_contact(*, identifier, identifier_type="ext_id"):
        if identifier_type == "ext_id":
            raise ApiError(status_code=404, body={})
        assert identifier == pro.email
        return _contact_on_file()

    mock_brevo_client.get_contact.side_effect = get_contact

    SyncBrevoContact(instance=pro)

    assert _types_sent(mock_brevo_client) == ["Prospect mécène TPT", "Coalition TPT"]


@pytest.mark.django_db
def test_sync_brevo_contact_sends_nothing_when_it_cannot_read_the_types(pro, mock_brevo_client):
    mock_brevo_client.get_contact.side_effect = ApiError(status_code=503, body={})

    result = SyncBrevoContact(instance=pro)

    assert result.failed_with_transient_error
    mock_brevo_client.upsert_contact.assert_not_called()
