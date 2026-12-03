from techpourtoutes.mailers.account_mailer import AccountMailer

from ..base import BaseService


class SoftDeleteUser(BaseService):
    def perform(self, *, user):
        jobirl_id = user.jobirl_user_id
        AccountMailer.deletion_confirmation(user=user)
        if jobirl_id is not None:
            AccountMailer.request_jobirl_account_deletion(user=user)
        if hasattr(user, "pro") and "workshops" in user.pro.engagements:
            AccountMailer.request_latitudes_account_deletion(user=user)
        _profile_of(user).soft_delete()


def _profile_of(user):
    """A role soft-deletes what it holds along with her account; an account without any role,
    only itself."""
    return getattr(user, "pro", None) or getattr(user, "beneficiary", None) or user
