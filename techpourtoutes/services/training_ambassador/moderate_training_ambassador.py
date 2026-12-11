from ...mailers import TrainingAmbassadorMailer
from ...models import User
from ..base import BaseService

_MAILER_BY_STATUS = {
    User.TrainingAmbassadorStatus.APPROVED: TrainingAmbassadorMailer.approved,
    User.TrainingAmbassadorStatus.REJECTED: TrainingAmbassadorMailer.rejected,
}


class ModerateTrainingAmbassador(BaseService):
    """Applies the team's decision on her request and tells her. A request put back to pending
    awaits a decision: nothing to tell her yet."""

    def perform(self, *, training_ambassador, status):
        training_ambassador.training_ambassador_status = status
        training_ambassador.save()
        if status in _MAILER_BY_STATUS:
            _MAILER_BY_STATUS[status](training_ambassador=training_ambassador)
