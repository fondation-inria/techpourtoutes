from http import HTTPStatus

from django.conf import settings

from .base_service import DiscordApiBaseService


class CheckDiscordGuildMembership(DiscordApiBaseService):
    """Asks whether a Discord account is on the server with the training ambassadors' role:
    Discord answers 404 when it is not on the server."""

    tolerated_status_codes = frozenset({HTTPStatus.NOT_FOUND})

    def perform(self, *, user_id):
        response = self.request(method="fetch_guild_member", user_id=user_id)
        self.member_with_role = (
            response.status_code != HTTPStatus.NOT_FOUND
            and settings.DISCORD_TRAINING_AMBASSADOR_ROLE_ID in response.json()["roles"]
        )
