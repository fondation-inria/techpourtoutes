from django import forms
from django.utils.translation import gettext_lazy as _

from techpourtoutes.validators import POSTAL_CODE_VALIDATOR

from ....models import Pro
from ...fields import PhoneNumberField
from ...mixins import StructureFormMixin


class ProEditUserForm(StructureFormMixin, forms.Form):
    first_name = forms.CharField(label=_("Prénom*"))
    last_name = forms.CharField(label=_("Nom*"))
    phone = PhoneNumberField(region="FR", label=_("Numéro de téléphone"), required=False)
    structure_type = forms.ChoiceField(
        label=_("Type de structure*"),
        choices=[("", _("Sélectionner une option")), *Pro.StructureType.choices],
    )
    structure_name = forms.CharField(label=_("Structure*"), required=False)
    structure_school_search_id = forms.CharField(widget=forms.HiddenInput, required=False)
    structure_school_not_found = forms.BooleanField(widget=forms.HiddenInput, required=False)
    job_title = forms.CharField(label=_("Métier"), required=False)
    postal_code = forms.CharField(
        label=_("Code postal"),
        required=False,
        validators=[POSTAL_CODE_VALIDATOR],
    )

    def __init__(self, *args, pro=None, **kwargs):
        if pro is not None:
            kwargs.setdefault(
                "initial",
                {
                    "first_name": pro.user.first_name,
                    "last_name": pro.user.last_name,
                    "phone": pro.user.phone.as_national if pro.user.phone else "",
                    "structure_type": pro.structure_type,
                    "structure_name": pro.structure_name,
                    "job_title": pro.job_title,
                    "postal_code": pro.user.postal_code,
                },
            )
            self.saved_structure = (pro.structure_type, pro.structure_name)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        self.clean_structure(cleaned_data)
        return cleaned_data

    def save(self, pro):
        data = self.cleaned_data
        pro.user.first_name = data["first_name"]
        pro.user.last_name = data["last_name"]
        pro.user.phone = data["phone"]
        pro.structure_type = data["structure_type"]
        pro.structure_name = data["structure_name"]
        if "structure_school" in data:
            pro.structure_school = data["structure_school"]
        pro.job_title = data["job_title"]
        pro.user.postal_code = data["postal_code"]
        pro.save()
        return pro
