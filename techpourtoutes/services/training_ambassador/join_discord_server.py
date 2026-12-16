from django.db import transaction

from ...models import User
from ...tasks import remove_discord_guild_member_task
from ..base import BaseService
from ..discord_api.add_guild_member import BANNED_MESSAGE, AddDiscordGuildMember
from ..discord_api.check_guild_ban import CheckDiscordGuildBan
from ..discord_api.identify_user import IdentifyDiscordUser

ALREADY_LINKED_MESSAGE = "Ce compte Discord est déjà relié à un autre compte TechPourToutes."
NO_LONGER_ALLOWED_MESSAGE = "Ce compte n'a plus accès au serveur Discord."
LINKED_MEANWHILE_MESSAGE = "Un autre compte Discord vient d'être relié à ce compte : réessayez."


class JoinDiscordServer(BaseService):
    """Adds her to the Discord server with the account she just authorised, and links it to
    hers. Only one Discord account stays in: the one she linked before is removed — unless it
    was banned from the server, which bans her whatever the Discord account she comes back
    with. Discord says whether it is, so that a ban lifted there lets her back."""

    def perform(self, *, user, code, redirect_uri):
        identity = IdentifyDiscordUser(code=code, redirect_uri=redirect_uri)
        if identity.failure:
            self.fail_with_errors(identity)
        if self._linked_to_someone_else(user, identity.user_id):
            self.fail(ALREADY_LINKED_MESSAGE)
        if user.discord_user_id not in (None, identity.user_id):
            self._refuse_if_banned(user.discord_user_id)
        membership = AddDiscordGuildMember(
            user_id=identity.user_id, access_token=identity.access_token
        )
        if membership.failure:
            self.fail_with_errors(membership)
        refusal = self._link(user, identity.user_id)
        if refusal:
            self._leave_discord_server(identity.user_id)
            self.fail(refusal)

    def _linked_to_someone_else(self, user, discord_user_id):
        return (
            User.all_objects.filter(discord_user_id=discord_user_id).exclude(pk=user.pk).exists()
        )

    def _refuse_if_banned(self, discord_user_id):
        ban = CheckDiscordGuildBan(user_id=discord_user_id)
        if ban.failure:
            self.fail_with_errors(ban)
        if ban.banned:
            self.fail(BANNED_MESSAGE)

    def _link(self, user, discord_user_id):
        """Links her Discord account, or says why it cannot be. Her account is read again under
        the lock the moderation takes: she may have lost her access while Discord answered, or
        linked from another tab a Discord account whose ban was not checked."""
        with transaction.atomic():
            account = User.all_objects.select_for_update().get(pk=user.pk)
            if not (account.is_active and account.is_approved_training_ambassador):
                return NO_LONGER_ALLOWED_MESSAGE
            previous_discord_user_id = account.discord_user_id
            if previous_discord_user_id not in (user.discord_user_id, discord_user_id):
                return LINKED_MEANWHILE_MESSAGE
            account.discord_user_id = user.discord_user_id = discord_user_id
            account.save(update_fields=["discord_user_id"])
        if previous_discord_user_id not in (None, discord_user_id):
            self._leave_discord_server(previous_discord_user_id)
        return None

    def _leave_discord_server(self, discord_user_id):
        transaction.on_commit(lambda: remove_discord_guild_member_task.delay(discord_user_id))
