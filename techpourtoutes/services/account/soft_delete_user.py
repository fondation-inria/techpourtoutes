from django.db import transaction

from techpourtoutes.mailers.account_mailer import AccountMailer
from techpourtoutes.tasks import remove_discord_guild_member_task

from ..base import BaseService


class SoftDeleteUser(BaseService):
    def perform(self, *, user):
        jobirl_id = user.jobirl_user_id
        discord_user_id = user.discord_user_id
        AccountMailer.deletion_confirmation(user=user)
        if jobirl_id is not None:
            AccountMailer.request_jobirl_account_deletion(user=user)
        if user.is_pro and "workshops" in user.engagements:
            AccountMailer.request_latitudes_account_deletion(user=user)
        user.soft_delete()
        if discord_user_id is not None:
            self._leave_discord_server(discord_user_id)

    def _leave_discord_server(self, discord_user_id):
        transaction.on_commit(lambda: remove_discord_guild_member_task.delay(discord_user_id))
