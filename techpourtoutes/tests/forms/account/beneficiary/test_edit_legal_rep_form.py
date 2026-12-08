from techpourtoutes.forms import BeneficiaryLegalRepEditForm


def test_edit_legal_rep_form_rejects_an_accented_email():
    form = BeneficiaryLegalRepEditForm(
        data={"legal_representative_email": "romane@conseil-ia-numérique.fr"}
    )

    assert not form.is_valid()
    assert form.errors["legal_representative_email"] == [
        "Une adresse mail ne peut pas contenir d'accent."
    ]
