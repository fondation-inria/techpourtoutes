import pytest

from techpourtoutes.services.discord_api.check_guild_ban import CheckDiscordGuildBan

BAN_URL = "https://discord.com/api/v10/guilds/42/bans/1234"

pytestmark = pytest.mark.usefixtures("discord_settings")


def test_check_guild_ban_finds_a_banned_account(httpx_mock):
    httpx_mock.add_response(url=BAN_URL, json={"reason": None, "user": {"id": "1234"}})

    result = CheckDiscordGuildBan(user_id=1234)

    assert result.success
    assert result.banned


def test_check_guild_ban_finds_no_ban_for_an_account_never_banned(httpx_mock):
    httpx_mock.add_response(url=BAN_URL, status_code=404)

    result = CheckDiscordGuildBan(user_id=1234)

    assert result.success
    assert not result.banned


def test_check_guild_ban_fails_when_the_bot_may_not_read_the_bans(httpx_mock):
    httpx_mock.add_response(url=BAN_URL, status_code=403)

    assert CheckDiscordGuildBan(user_id=1234).failure
