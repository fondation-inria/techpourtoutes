from ...mailers import ConsortiumMailer, TrainingAmbassadorMailer
from ..base import BaseService

NOT_A_PARTNER_SCHOOL = (
    "L'ambassadorat étudiant est réservé aux étudiantes du supérieur d'un établissement "
    "partenaire."
)


class SignUpAsTrainingAmbassador(BaseService):
    """A beneficiary studying at a partner school becomes its training ambassador."""

    def perform(self, *, user, phone):
        if not user.may_become_training_ambassador:
            self.fail(NOT_A_PARTNER_SCHOOL)
        user.is_training_ambassador = True
        user.training_ambassador_status = user.TrainingAmbassadorStatus.PENDING
        if phone:
            user.phone = phone
        user.save()
        ConsortiumMailer.training_ambassador_signed_up(
            training_ambassador=user, training_experience=user.partner_school_training
        )
        TrainingAmbassadorMailer.welcome(training_ambassador=user)
