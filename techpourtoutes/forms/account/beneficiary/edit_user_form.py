from django import forms
from django.utils.translation import gettext_lazy as _

from techpourtoutes.forms.fields import PhoneNumberField
from techpourtoutes.validators import POSTAL_CODE_VALIDATOR


class BeneficiaryEditUserForm(forms.Form):
    first_name = forms.CharField(label=_("Prénom*"))
    last_name = forms.CharField(label=_("Nom*"))
    email = forms.EmailField(label=_("Email*"))
    phone = PhoneNumberField(region="FR", label=_("Numéro de téléphone"), required=False)
    birth_date = forms.DateField(label=_("Date de naissance"), required=False)
    postal_code = forms.CharField(
        label=_("Code postal"),
        required=False,
        validators=[POSTAL_CODE_VALIDATOR],
    )

    def __init__(self, *args, beneficiary=None, **kwargs):
        if beneficiary is not None:
            kwargs.setdefault(
                "initial",
                {
                    "first_name": beneficiary.user.first_name,
                    "last_name": beneficiary.user.last_name,
                    "email": beneficiary.user.email,
                    "phone": beneficiary.user.phone.as_national if beneficiary.user.phone else "",
                    "birth_date": beneficiary.birth_date,
                    "postal_code": beneficiary.user.postal_code,
                },
            )
        super().__init__(*args, **kwargs)
        self.fields["email"].disabled = True
        self.fields["email"].required = False
        self.fields["birth_date"].disabled = True

    def save(self, beneficiary):
        data = self.cleaned_data
        beneficiary.user.first_name = data["first_name"]
        beneficiary.user.last_name = data["last_name"]
        beneficiary.user.phone = data["phone"]
        beneficiary.birth_date = data["birth_date"]
        beneficiary.user.postal_code = data["postal_code"]
        beneficiary.save()
        return beneficiary
