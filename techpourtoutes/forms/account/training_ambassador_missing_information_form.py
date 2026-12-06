from django import forms
from django.db.models import F
from django.utils.translation import gettext_lazy as _

from ...models import TrainingExperience


class TrainingAmbassadorMissingInformationForm(forms.Form):
    """What a pro made a training ambassador never gave: her birth date, which may make her a
    beneficiary too, and the level of her last training."""

    birth_date = forms.DateField(
        label=_("Date de naissance*"), input_formats=["%Y-%m-%d", "%d/%m/%Y"]
    )
    level = forms.ChoiceField(
        label=_("Niveau actuel d'étude*"),
        choices=[
            ("", _("Sélectionner une option")),
            *[(level.value, level.label) for level in TrainingExperience.LEVELS],
        ],
    )

    def save(self, user):
        user.birth_date = self.cleaned_data["birth_date"]
        user.is_beneficiary = user.is_beneficiary or user.qualifies_as_beneficiary
        user.save()
        last_training = user.training_experiences.order_by(
            F("start_date").desc(nulls_last=True), "-created_at"
        ).first()
        if last_training:
            last_training.level = self.cleaned_data["level"]
            last_training.save()
