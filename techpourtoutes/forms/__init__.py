from .account import (
    BeneficiaryEditUserForm,
    BeneficiaryLegalRepEditForm,
    DestroyUserForm,
    ProEditUserForm,
    TrainingAmbassadorMissingInformationForm,
    TrainingExperienceForm,
    UserCommunicationForm,
    UserEmailChangeForm,
)
from .auth import LoginRequestForm, VerificationCodeForm
from .beneficiary_inscription import (
    BeneficiaryEmailForm,
    BeneficiaryHigherEducationTrainingExperienceForm,
    BeneficiaryHighSchoolTrainingExperienceForm,
    BeneficiaryIdentityForm,
    BeneficiaryLastDiplomaTrainingExperienceForm,
    BeneficiaryMakeuseProjectSubmissionForm,
    BeneficiaryMentoringSignUpForm,
    BeneficiaryStudyStatusForm,
    BeneficiaryTrainingAmbassadorForm,
    BeneficiaryTrainingAmbassadorRequestForm,
    StudyStatus,
)
from .coalition_inscription import CoalitionEmailForm, CoalitionIdentityForm
from .event import EventDetailsForm, EventLocationForm, EventSubcategoryForm
from .legal_representative_authorization_form import LegalRepresentativeAuthorizationForm
from .manifeste_signature_form import ManifesteSignatureForm
from .pro_inscription import (
    ProAdditionalInformationForm,
    ProEngagementsForm,
    ProSponsorForm,
    ProWorkshopRequestForm,
)
from .training_ambassador_inscription import (
    TrainingAmbassadorProgramForm,
    TrainingAmbassadorStudiesForm,
)
from .upcoming_feature_notification_form import UpcomingFeatureNotificationForm

__all__ = [
    "BeneficiaryEmailForm",
    "CoalitionEmailForm",
    "CoalitionIdentityForm",
    "BeneficiaryHigherEducationTrainingExperienceForm",
    "BeneficiaryHighSchoolTrainingExperienceForm",
    "BeneficiaryIdentityForm",
    "BeneficiaryLastDiplomaTrainingExperienceForm",
    "BeneficiaryMakeuseProjectSubmissionForm",
    "BeneficiaryMentoringSignUpForm",
    "BeneficiaryStudyStatusForm",
    "BeneficiaryTrainingAmbassadorForm",
    "BeneficiaryTrainingAmbassadorRequestForm",
    "BeneficiaryLegalRepEditForm",
    "BeneficiaryEditUserForm",
    "TrainingExperienceForm",
    "UserCommunicationForm",
    "StudyStatus",
    "DestroyUserForm",
    "TrainingAmbassadorMissingInformationForm",
    "TrainingAmbassadorProgramForm",
    "TrainingAmbassadorStudiesForm",
    "UserEmailChangeForm",
    "UpcomingFeatureNotificationForm",
    "EventSubcategoryForm",
    "EventDetailsForm",
    "EventLocationForm",
    "LegalRepresentativeAuthorizationForm",
    "LoginRequestForm",
    "ManifesteSignatureForm",
    "ProEditUserForm",
    "ProEngagementsForm",
    "ProAdditionalInformationForm",
    "ProSponsorForm",
    "ProWorkshopRequestForm",
    "VerificationCodeForm",
]
