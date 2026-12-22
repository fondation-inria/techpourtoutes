import pytest

from techpourtoutes.forms import BeneficiaryTrainingAmbassadorForm
from techpourtoutes.forms.fields import INVALID_PHONE_NUMBER_MESSAGE


def test_training_ambassador_form_leaves_the_phone_optional():
    form = BeneficiaryTrainingAmbassadorForm(data={})

    assert form.is_valid()
    assert form.cleaned_data["phone"] == ""


@pytest.mark.django_db
def test_training_ambassador_form_rejects_an_invalid_phone_with_the_site_wide_message():
    form = BeneficiaryTrainingAmbassadorForm(data={"phone": "pas un numéro"})

    assert not form.is_valid()
    assert form.errors["phone"] == [INVALID_PHONE_NUMBER_MESSAGE]
