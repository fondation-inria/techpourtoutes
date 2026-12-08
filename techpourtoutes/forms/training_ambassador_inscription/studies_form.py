from django import forms
from django.utils.translation import gettext_lazy as _

from ...models import School, TrainingExperience
from ...utils.school_year import current_school_year_end_date, current_school_year_start_date
from ..beneficiary_inscription.base_training_experience_form import level_choices
from ..fields import PhoneNumberField
from ..mixins import TrainingExperienceFormMixin
from ..validators import FORMATION_LABEL_MAX_LENGTH, SCHOOL_LABEL_MAX_LENGTH


class TrainingAmbassadorStudiesForm(TrainingExperienceFormMixin, forms.Form):
    """Her higher-ed studies at a partner school: unlike the formation, the school has no
    free-text fallback, hence no `school_not_found` flag."""

    birth_date = forms.DateField(
        label=_("Quelle est votre date de naissance ?*"), input_formats=["%Y-%m-%d", "%d/%m/%Y"]
    )
    level = forms.ChoiceField(
        label=_("Quel est votre niveau d'études actuel ?*"),
        choices=level_choices(TrainingExperience.HIGHER_ED_LEVELS),
    )
    school_label = forms.CharField(
        widget=forms.HiddenInput,
        required=False,
        max_length=SCHOOL_LABEL_MAX_LENGTH,
        label=_("Dans quel établissement étudiez-vous ?*"),
    )
    school_id = forms.CharField(widget=forms.HiddenInput, required=False)
    formation_label = forms.CharField(
        widget=forms.HiddenInput,
        required=False,
        max_length=FORMATION_LABEL_MAX_LENGTH,
        label=_("Quelle est votre formation ?*"),
    )
    formation_id = forms.CharField(widget=forms.HiddenInput, required=False)
    formation_not_found = forms.BooleanField(widget=forms.HiddenInput, required=False)
    phone = PhoneNumberField(required=False, region="FR", label=_("Votre numéro de téléphone"))

    def clean(self):
        cleaned_data = super().clean()
        self.resolve_school_for_level(
            cleaned_data.get("level"), School.objects.training_ambassador()
        )
        self.resolve_formation()
        self.validate_free_text()
        return cleaned_data

    def validate_birth_date_alone(self):
        """When her school is not a partner, her birth date is all this screen still has to say
        about whether she may join the program: the rest of it is left unjudged."""
        self.is_valid()
        for name in [name for name in self.errors if name != "birth_date"]:
            del self.errors[name]
        return self.cleaned_data.get("birth_date")

    def save(self, user):
        return self.save_training(
            TrainingExperience(
                user=user,
                start_date=current_school_year_start_date(),
                end_date=current_school_year_end_date(),
            )
        )
