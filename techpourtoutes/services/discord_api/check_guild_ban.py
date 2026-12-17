from http import HTTPStatus

from .base_service import DiscordApiBaseService


class CheckDiscordGuildBan(DiscordApiBaseService):
    """Asks whether a Discord account is banned from the server: Discord answers 404 when not."""

    tolerated_status_codes = frozenset({HTTPStatus.NOT_FOUND})

    def perform(self, *, user_id):
        response = self.request(method="fetch_guild_ban", user_id=user_id)
        self.banned = response.status_code != HTTPStatus.NOT_FOUND
