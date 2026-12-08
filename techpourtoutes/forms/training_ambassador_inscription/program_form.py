from django.utils.translation import gettext_lazy as _

from ..beneficiary_inscription import BeneficiaryHigherEducationTrainingExperienceForm
from ..fields import PhoneNumberField


class TrainingAmbassadorProgramForm(BeneficiaryHigherEducationTrainingExperienceForm):
    """Her training, when her school is no partner and she joins the program instead: searched
    in the whole higher-ed catalogue, still spoken to as to the coalition."""

    postal_code_required = _("Indiquez votre code postal.")

    phone = PhoneNumberField(required=False, region="FR", label=_("Votre numéro de téléphone"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["level"].label = _("Quel est votre niveau d'études actuel ?*")
        self.fields["school_label"].label = _("Dans quel établissement étudiez-vous ?*")
        self.fields["formation_label"].label = _("Quelle est votre formation ?*")
        self.fields["postal_code"].label = _("Quel est votre code postal ?")
