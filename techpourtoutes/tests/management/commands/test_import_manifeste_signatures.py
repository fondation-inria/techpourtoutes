from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from brevo.core.api_error import ApiError
from brevo.core.unchecked_base_model import construct_type
from brevo.types.get_contacts import GetContacts
from django.core.management import call_command
from django.core.management.base import CommandError

from techpourtoutes.models import ManifesteSignature, User

pytestmark = pytest.mark.django_db

SIGNED_AT = datetime(2026, 5, 15, 8, 30, tzinfo=UTC)


def _contact(**overrides):
    """What Brevo answers, before its SDK reads it."""
    return {
        "id": 7,
        "email": "Ada@example.com",
        "emailBlacklisted": False,
        "smsBlacklisted": False,
        "createdAt": "2026-05-15T10:30:00.000+02:00",
        "modifiedAt": "2026-05-15T10:30:00.000+02:00",
        "listIds": [16],
        "attributes": {"PRENOM": "Ada", "NOM": "Lovelace", "NOM_DE_LA_STRUCTURE": "Inria"},
        **overrides,
    }


@pytest.fixture
def import_contacts(mock_brevo_sdk):
    def run(*contacts):
        api = mock_brevo_sdk.return_value.contacts
        api.get_contacts_from_list.return_value = construct_type(
            type_=GetContacts, object_={"contacts": list(contacts), "count": len(contacts)}
        )
        call_command("import_manifeste_signatures")

    return run


def test_import_keeps_who_signed_and_when(import_contacts):
    import_contacts(_contact())

    signature = ManifesteSignature.objects.get()
    assert signature.first_name == "Ada"
    assert signature.last_name == "Lovelace"
    assert signature.email == "ada@example.com"
    assert signature.structure_name == "Inria"
    assert signature.created_at == SIGNED_AT


def test_import_dates_back_someone_who_signed_again_on_the_site(import_contacts, sign_manifeste):
    sign_manifeste("ada@example.com", structure_name="CNRS")

    import_contacts(_contact())

    signature = ManifesteSignature.objects.get()
    assert signature.structure_name == "CNRS"
    assert signature.created_at == SIGNED_AT


def test_import_leaves_out_an_incomplete_contact_and_names_it(import_contacts, capsys):
    incomplete = _contact(
        id=8, email="grace@example.com", attributes={"PRENOM": "Grace", "NOM": "Hopper"}
    )

    import_contacts(_contact(), incomplete)

    assert ManifesteSignature.objects.get().email == "ada@example.com"
    output = capsys.readouterr().out
    assert "8 (NOM_DE_LA_STRUCTURE)" in output
    assert "grace@example.com" not in output


def test_import_fails_loudly_when_brevo_does(mock_brevo_sdk):
    api = mock_brevo_sdk.return_value.contacts
    api.get_contacts_from_list.side_effect = ApiError(status_code=503, body={})

    with pytest.raises(CommandError, match="503"):
        call_command("import_manifeste_signatures")


def test_import_refuses_to_run_without_the_manifeste_list(settings, mock_brevo_sdk):
    settings.BREVO_MANIFESTE_LIST_ID = 0

    with pytest.raises(CommandError, match="BREVO_MANIFESTE_LIST_ID"):
        call_command("import_manifeste_signatures")


def _types_sent(mock_brevo_sdk):
    calls = mock_brevo_sdk.return_value.contacts.update_contact.call_args_list
    return {call.args[0]: call.kwargs["attributes"] for call in calls}


def test_import_types_the_signatories_in_brevo(import_contacts, mock_brevo_sdk, pro):
    """They were all typed as pros. What the team set by hand stays."""
    contact = _contact()
    contact["attributes"]["TYPES_DE_CONTACT"] = ["Partenaire TpT", "Coalition TPT"]
    pro_contact = _contact(id=8, email=pro.email)
    mock_brevo_sdk.reset_mock()

    import_contacts(contact, pro_contact)

    assert _types_sent(mock_brevo_sdk) == {
        "ada@example.com": {"TYPES_DE_CONTACT": ["Partenaire TpT", "Signataire manifeste"]},
        "alice@example.com": {"TYPES_DE_CONTACT": ["Coalition TPT", "Signataire manifeste"]},
    }


def test_import_only_reads_brevo_while_the_sync_is_off(import_contacts, mock_brevo_sdk, settings):
    settings.BREVO_SYNC_ENABLED = False

    import_contacts(_contact())

    assert ManifesteSignature.objects.exists()
    assert _types_sent(mock_brevo_sdk) == {}


def test_import_names_the_contacts_brevo_would_not_type(import_contacts, mock_brevo_sdk):
    api = mock_brevo_sdk.return_value.contacts
    api.update_contact.side_effect = ApiError(status_code=400, body={"message": "unknown value"})

    with pytest.raises(CommandError, match="7 : .*unknown value"):
        import_contacts(_contact())

    assert ManifesteSignature.objects.exists()


@pytest.mark.parametrize(
    ("newsletter", "days_after_signing", "unsubscribed"),
    [(False, 1, True), (True, 1, False), (False, -1, False)],
)
def test_import_unsubscribes_who_signed_up_afterwards_without_the_newsletter(
    import_contacts, capsys, pro, newsletter, days_after_signing, unsubscribed
):
    User.objects.filter(pk=pro.pk).update(
        brevo_sync_enabled=newsletter,
        created_at=SIGNED_AT + timedelta(days=days_after_signing),
    )
    command = "techpourtoutes.management.commands.import_manifeste_signatures"

    with patch(f"{command}.UnsubscribeManifesteSignatory") as unsubscribe:
        unsubscribe.return_value.success = True
        unsubscribe.return_value.errors = []
        import_contacts(_contact(email=pro.email))

    assert unsubscribe.called is unsubscribed
    assert ManifesteSignature.objects.filter(email=pro.email).exists()
    assert f"{int(unsubscribed)} désinscrite(s)" in capsys.readouterr().out
