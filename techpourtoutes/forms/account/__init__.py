from .beneficiary.edit_legal_rep_form import BeneficiaryLegalRepEditForm
from .beneficiary.edit_user_form import BeneficiaryEditUserForm
from .destroy_user_form import DestroyUserForm
from .discord_terms_form import DiscordTermsForm
from .pro.edit_user_form import ProEditUserForm
from .training_ambassador_missing_information_form import TrainingAmbassadorMissingInformationForm
from .training_experience_form import TrainingExperienceForm
from .user_communication_form import UserCommunicationForm
from .user_email_change_form import UserEmailChangeForm

__all__ = [
    "BeneficiaryEditUserForm",
    "BeneficiaryLegalRepEditForm",
    "TrainingExperienceForm",
    "UserCommunicationForm",
    "DestroyUserForm",
    "DiscordTermsForm",
    "TrainingAmbassadorMissingInformationForm",
    "UserEmailChangeForm",
    "ProEditUserForm",
]
