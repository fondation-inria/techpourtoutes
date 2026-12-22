from django.conf import settings

from techpourtoutes.models import User
from techpourtoutes.services.base import BaseService
from techpourtoutes.services.brevo_api.delete_contact import DeleteBrevoContact
from techpourtoutes.services.contact.sync_brevo_contact import SyncBrevoContact


class UnsubscribeManifesteSignatory(BaseService):
    """Takes her out of the manifeste list, by her email: a signatory may have no account, or one
    Brevo never heard of. An address Brevo does not know has nothing to leave. The contact of an
    account that stays subscribed is synced again, as its types may name her a signatory."""

    def perform(self, *, email) -> None:
        if not settings.BREVO_MANIFESTE_LIST_ID:
            return
        result = DeleteBrevoContact(email=email, list_ids=[settings.BREVO_MANIFESTE_LIST_ID])
        if result.failure and result.status_code != 404:
            self.fail_with_errors(result)
        account = User.objects.filter(email=email, brevo_sync_enabled=True).first()
        if not account:
            return
        result = SyncBrevoContact(instance=account)
        if result.failure:
            self.fail_with_errors(result)
