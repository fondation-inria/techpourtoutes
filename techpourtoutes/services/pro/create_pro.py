from ...forms.pro_inscription import EVENTS, OTHER
from ...mailers import ProMailer
from ...models import Pro, User
from ..base import BaseService
from .pro_engagement_mixin import ProEngagementMixin


class CreatePro(ProEngagementMixin, BaseService):
    """Creates the pro who went through the inscription funnel, along with what each of her
    engagements calls for."""

    def perform(
        self,
        *,
        identity,
        engagements,
        training_ambassador_form=None,
        workshop_request_form=None,
        additional_information=None,
    ):
        self.chosen = engagements["engagements"]
        self.pro = Pro(user=User(username=identity["email"], email=identity["email"]))
        self._apply_identity(identity)
        self._save_pro_with(
            training_ambassador_form, workshop_request_form, additional_information
        )

        ProMailer.welcome(pro=self.pro, code=self.pro.user.issue_login_code())
        self._notify_about_engagements(self.chosen, {OTHER: engagements["message"]})

    def _apply_identity(self, identity):
        self.pro.user.civility = identity["civility"]
        self.pro.user.first_name = identity["first_name"]
        self.pro.user.last_name = identity["last_name"]
        self.pro.user.brevo_sync_enabled = identity["newsletter_consent"]
        self.pro.engagements = [
            engagement for engagement in self.chosen if engagement not in (EVENTS, OTHER)
        ]
