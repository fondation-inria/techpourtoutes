from django.db import transaction

from ...mailers import TrainingAmbassadorMailer
from ...models import User
from ..base import BaseService

Status = User.TrainingAmbassadorStatus

# What became of her request, as told to the team: « La demande a été validée ».
DONE = {
    Status.PENDING: "remise en attente",
    Status.APPROVED: "validée",
    Status.REJECTED: "refusée",
}

_MAILER_BY_STATUS = {
    Status.APPROVED: TrainingAmbassadorMailer.approved,
    Status.REJECTED: TrainingAmbassadorMailer.rejected,
}


class ModerateTrainingAmbassador(BaseService):
    """Applies the team's decision on her request and tells her. A request put back to pending
    awaits a decision: nothing to tell her yet.

    The decision is taken on the status she was seen with: should another member of the team
    have changed it meanwhile, theirs stands, and she is told only once."""

    def perform(self, *, training_ambassador, status):
        with transaction.atomic():
            stored = (
                User.objects.select_for_update()
                .values_list("training_ambassador_status", flat=True)
                .get(pk=training_ambassador.pk)
            )
            if stored != training_ambassador.training_ambassador_status:
                training_ambassador.training_ambassador_status = stored
                self.fail(f"Cette demande a été {DONE[stored]} entre-temps.")
            training_ambassador.training_ambassador_status = status
            training_ambassador.save()
        if status in _MAILER_BY_STATUS:
            _MAILER_BY_STATUS[status](training_ambassador=training_ambassador)
