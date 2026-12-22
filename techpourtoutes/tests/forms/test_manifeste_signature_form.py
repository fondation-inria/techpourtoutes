import pytest

from techpourtoutes.forms import ManifesteSignatureForm


def test_manifeste_signature_form_rejects_an_accented_email():
    form = ManifesteSignatureForm(data={"email": "test@numérique.fr"})

    assert not form.is_valid()
    assert form.errors["email"] == ["Une adresse mail ne peut pas contenir d'accent."]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("first_name", "a" * 151),
        ("last_name", "a" * 151),
        ("email", f"{'a' * 250}@example.com"),
        ("structure_name", "a" * 256),
    ],
)
def test_manifeste_signature_form_rejects_what_the_database_cannot_hold(field, value):
    assert field in ManifesteSignatureForm(data={field: value}).errors
