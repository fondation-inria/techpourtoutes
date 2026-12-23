import pytest
from django.urls import reverse

from techpourtoutes.models import ManifesteSignature

CHANGELIST = "admin:techpourtoutes_manifestesignature_changelist"
ADD = "admin:techpourtoutes_manifestesignature_add"
CHANGE = "admin:techpourtoutes_manifestesignature_change"
DELETE = "admin:techpourtoutes_manifestesignature_delete"

MANON = {
    "first_name": "Manon",
    "last_name": "Desbordes",
    "email": "manon@example.com",
    "structure_name": "Latitudes",
}


@pytest.fixture
def signature(db):
    signature = ManifesteSignature(**MANON)
    signature.save()
    return signature


def test_manifeste_signature_changelist_searches_the_signatures(verified_admin_client, signature):
    found = verified_admin_client.get(reverse(CHANGELIST), {"q": "latitudes"})
    missed = verified_admin_client.get(reverse(CHANGELIST), {"q": "inria"})

    assert "manon@example.com" in found.content.decode()
    assert "manon@example.com" not in missed.content.decode()


def test_manifeste_signature_add_refuses_an_address_that_signed_whatever_its_case(
    verified_admin_client, signature
):
    response = verified_admin_client.post(reverse(ADD), {**MANON, "email": "Manon@Example.com"})

    assert "email" in response.context["adminform"].form.errors
    assert ManifesteSignature.objects.count() == 1


def test_manifeste_signatures_are_closed_to_a_moderator(verified_moderator_client):
    assert verified_moderator_client.get(reverse(CHANGELIST)).status_code == 403
