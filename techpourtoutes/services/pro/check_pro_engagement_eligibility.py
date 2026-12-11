from django.utils.translation import gettext_lazy as _

from ...models import Pro
from ..base import BaseService

_ALREADY_TAKEN_ON = _("Vous avez déjà pris cet engagement.")


class CheckProEngagementEligibility(BaseService):
    """Fails when `pro` may not take on `engagement`, with `refusal_reason` saying why. A
    sponsorship or a workshop can be given again and again."""

    refusal_reason = None

    def perform(self, *, pro, engagement):
        if engagement in pro.engagements and engagement not in Pro.REPEATABLE_ENGAGEMENTS:
            self._refuse(_ALREADY_TAKEN_ON)

    def _refuse(self, reason):
        self.refusal_reason = reason
        self.fail(str(reason))
