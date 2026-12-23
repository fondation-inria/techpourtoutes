from types import SimpleNamespace

from techpourtoutes.services.brevo_api.fetch_list_contacts import FetchBrevoListContacts


def test_fetch_brevo_list_contacts_reads_every_page(mock_brevo_client):
    mock_brevo_client.get_contacts_from_list.side_effect = [
        SimpleNamespace(contacts=["ada", "grace"], count=3),
        SimpleNamespace(contacts=["hedy"], count=3),
    ]

    result = FetchBrevoListContacts(list_id=16)

    assert result.contacts == ["ada", "grace", "hedy"]
    offsets = [
        call.kwargs["offset"] for call in mock_brevo_client.get_contacts_from_list.call_args_list
    ]
    assert offsets == [0, 2]
