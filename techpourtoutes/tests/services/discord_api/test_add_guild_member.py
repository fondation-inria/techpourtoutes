import pytest

from techpourtoutes.services.discord_api.add_guild_member import (
    BANNED_MESSAGE,
    AddDiscordGuildMember,
)

MEMBER_URL = "https://discord.com/api/v10/guilds/42/members/1234"
ROLE_URL = f"{MEMBER_URL}/roles/777"

pytestmark = pytest.mark.usefixtures("discord_settings")


def test_add_guild_member_adds_her_with_her_role(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=201)

    assert AddDiscordGuildMember(user_id=1234, access_token="abc").success
    assert len(httpx_mock.get_requests()) == 1


def test_add_guild_member_gives_her_role_to_one_already_on_the_server(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=204)
    httpx_mock.add_response(url=ROLE_URL, method="PUT", status_code=204)

    assert AddDiscordGuildMember(user_id=1234, access_token="abc").success
    assert httpx_mock.get_request(url=ROLE_URL)


def test_add_guild_member_fails_when_her_role_cannot_be_given(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=204)
    httpx_mock.add_response(url=ROLE_URL, method="PUT", status_code=403)

    assert AddDiscordGuildMember(user_id=1234, access_token="abc").failure


def test_add_guild_member_tells_one_banned_from_the_server(httpx_mock):
    httpx_mock.add_response(
        url=MEMBER_URL,
        method="PUT",
        status_code=403,
        json={"message": "The user is banned from this guild.", "code": 40007},
    )

    result = AddDiscordGuildMember(user_id=1234, access_token="abc")

    assert result.errors == [BANNED_MESSAGE]


def test_add_guild_member_fails_when_the_bot_may_not_add_her(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=403)

    assert AddDiscordGuildMember(user_id=1234, access_token="abc").failure
