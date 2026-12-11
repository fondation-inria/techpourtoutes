from django import forms
from django.utils.translation import gettext_lazy as _

from ..fields import PhoneNumberField


class BeneficiaryTrainingAmbassadorForm(forms.Form):
    phone = PhoneNumberField(required=False, region="FR", label=_("Ton numéro de téléphone"))
