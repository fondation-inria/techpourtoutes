from django.utils.translation import gettext_lazy as _

from ..beneficiary_inscription import BeneficiaryHigherEducationTrainingExperienceForm
from ..fields import BirthDateField, PhoneNumberField


class TrainingAmbassadorStudiesForm(BeneficiaryHigherEducationTrainingExperienceForm):
    """Her higher-ed studies, searched in the whole catalogue, spoken to as to the coalition:
    whether her school is a partner is only judged once she sent them."""

    postal_code_required = _("Indiquez votre code postal.")

    birth_date = BirthDateField(label=_("Quelle est votre date de naissance ?*"))
    phone = PhoneNumberField(required=False, region="FR", label=_("Votre numéro de téléphone"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["level"].label = _("Quel est votre niveau d'études actuel ?*")
        self.fields["school_label"].label = _("Dans quel établissement étudiez-vous ?*")
        self.fields["formation_label"].label = _("Quelle est votre formation ?*")
        self.fields["postal_code"].label = _("Quel est votre code postal ?")

    @property
    def at_a_partner_school(self):
        return self.school is not None and self.school.training_ambassador_eligible
