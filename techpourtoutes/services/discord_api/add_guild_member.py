from http import HTTPStatus

import httpx

from .base_service import DiscordApiBaseService

BANNED_MESSAGE = "Ce compte Discord a été banni du serveur."
# The JSON error code Discord answers for a user banned from the server.
BANNED_FROM_THE_SERVER = 40007


class AddDiscordGuildMember(DiscordApiBaseService):
    """Has the bot add her to the server with the training ambassadors' role. Discord ignores the
    role for one already there, who is given it on her own."""

    def perform(self, *, user_id, access_token):
        response = self.request(
            method="add_guild_member", user_id=user_id, access_token=access_token
        )
        if response.status_code == HTTPStatus.NO_CONTENT:
            self.request(method="add_guild_member_role", user_id=user_id)

    def failure_message(self, response: httpx.Response) -> str:
        if _error_code(response) == BANNED_FROM_THE_SERVER:
            return BANNED_MESSAGE
        return super().failure_message(response)


def _error_code(response):
    try:
        return response.json().get("code")
    except ValueError:
        return None
