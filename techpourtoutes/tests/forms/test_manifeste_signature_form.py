from techpourtoutes.forms import ManifesteSignatureForm


def test_manifeste_signature_form_rejects_an_accented_email():
    form = ManifesteSignatureForm(data={"email": "romane@conseil-ia-numérique.fr"})

    assert not form.is_valid()
    assert form.errors["email"] == ["Une adresse mail ne peut pas contenir d'accent."]
