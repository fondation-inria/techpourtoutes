import pytest

from techpourtoutes.services.discord_api.check_guild_membership import (
    CheckDiscordGuildMembership,
)

MEMBER_URL = "https://discord.com/api/v10/guilds/42/members/1234"

pytestmark = pytest.mark.usefixtures("discord_settings")


def test_check_guild_membership_finds_a_member_with_the_training_ambassador_role(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, json={"roles": ["111", "777"]})

    result = CheckDiscordGuildMembership(user_id=1234)

    assert result.success
    assert result.member_with_role


def test_check_guild_membership_tells_a_member_who_lost_the_role(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, json={"roles": ["111"]})

    result = CheckDiscordGuildMembership(user_id=1234)

    assert result.success
    assert not result.member_with_role


def test_check_guild_membership_tells_one_who_left_the_server(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, status_code=404)

    result = CheckDiscordGuildMembership(user_id=1234)

    assert result.success
    assert not result.member_with_role


def test_check_guild_membership_fails_when_the_bot_may_not_read_the_members(httpx_mock):
    httpx_mock.add_response(url=MEMBER_URL, status_code=403)

    assert CheckDiscordGuildMembership(user_id=1234).failure
