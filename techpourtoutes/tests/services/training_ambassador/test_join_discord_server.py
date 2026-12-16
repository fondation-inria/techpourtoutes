from unittest.mock import patch

import pytest

from techpourtoutes.models import Beneficiary, User
from techpourtoutes.services.discord_api.add_guild_member import BANNED_MESSAGE
from techpourtoutes.services.training_ambassador.join_discord_server import (
    ALREADY_LINKED_MESSAGE,
    LINKED_MEANWHILE_MESSAGE,
    NO_LONGER_ALLOWED_MESSAGE,
    JoinDiscordServer,
)

API_URL = "https://discord.com/api/v10"
MEMBER_URL = f"{API_URL}/guilds/42/members/1234"
PREVIOUS_BAN_URL = f"{API_URL}/guilds/42/bans/999"
REDIRECT_URI = "https://example.test/retour/"
REMOVAL_TASK = (
    "techpourtoutes.services.training_ambassador.join_discord_server"
    ".remove_discord_guild_member_task"
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("discord_settings")]


@pytest.fixture
def discord_identity(httpx_mock):
    """Discord recognises the code as the one of the Discord account 1234."""
    httpx_mock.add_response(url=f"{API_URL}/oauth2/token", json={"access_token": "abc"})
    httpx_mock.add_response(url=f"{API_URL}/users/@me", json={"id": "1234"})


@pytest.fixture
def other_account(db):
    other = Beneficiary(
        username="zoe@example.com",
        first_name="Zoé",
        last_name="Moreau",
        email="zoe@example.com",
        discord_user_id=1234,
    )
    other.save()
    return other


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_adds_her_and_links_her_discord_account(
    httpx_mock, training_ambassador
):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=201)

    result = JoinDiscordServer(
        user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
    )

    assert result.success
    training_ambassador.refresh_from_db()
    assert training_ambassador.discord_user_id == 1234


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_refuses_a_discord_account_linked_to_someone_else(
    training_ambassador, other_account
):
    result = JoinDiscordServer(
        user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
    )

    assert result.errors == [ALREADY_LINKED_MESSAGE]
    training_ambassador.refresh_from_db()
    assert training_ambassador.discord_user_id is None


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_refuses_a_discord_account_linked_to_a_deactivated_account(
    training_ambassador, other_account
):
    other_account.is_active = False
    other_account.save()

    result = JoinDiscordServer(
        user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
    )

    assert result.errors == [ALREADY_LINKED_MESSAGE]


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_leaves_her_unlinked_when_the_bot_cannot_add_her(
    httpx_mock, training_ambassador
):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=403)

    result = JoinDiscordServer(
        user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
    )

    assert result.failure
    training_ambassador.refresh_from_db()
    assert training_ambassador.discord_user_id is None


def test_join_discord_server_fails_when_discord_refuses_the_code(httpx_mock, training_ambassador):
    httpx_mock.add_response(url=f"{API_URL}/oauth2/token", status_code=400)

    result = JoinDiscordServer(user=training_ambassador, code="stale", redirect_uri=REDIRECT_URI)

    assert result.failure


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_removes_the_discord_account_she_linked_before(
    httpx_mock, training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 999
    training_ambassador.save()
    httpx_mock.add_response(url=PREVIOUS_BAN_URL, status_code=404)
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=201)

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        JoinDiscordServer(user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI)

    task.delay.assert_called_once_with(999)


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_keeps_the_account_she_links_again(
    httpx_mock, training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=204)
    httpx_mock.add_response(url=f"{MEMBER_URL}/roles/777", method="PUT", status_code=204)

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        result = JoinDiscordServer(
            user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
        )

    assert result.success
    task.delay.assert_not_called()


@pytest.mark.usefixtures("discord_identity")
@pytest.mark.parametrize(
    "meanwhile",
    [
        {"training_ambassador_status": User.TrainingAmbassadorStatus.REJECTED},
        {"is_active": False},
    ],
    ids=["approval_lost", "deactivated"],
)
def test_join_discord_server_removes_her_again_when_she_lost_her_access_meanwhile(
    httpx_mock, training_ambassador, django_capture_on_commit_callbacks, meanwhile
):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=201)
    User.all_objects.filter(pk=training_ambassador.pk).update(**meanwhile)

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        result = JoinDiscordServer(
            user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
        )

    assert result.errors == [NO_LONGER_ALLOWED_MESSAGE]
    task.delay.assert_called_once_with(1234)
    assert User.all_objects.get(pk=training_ambassador.pk).discord_user_id is None


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_refuses_her_when_another_discord_account_was_linked_meanwhile(
    httpx_mock, training_ambassador, django_capture_on_commit_callbacks
):
    httpx_mock.add_response(url=MEMBER_URL, method="PUT", status_code=201)
    User.objects.filter(pk=training_ambassador.pk).update(discord_user_id=999)

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        result = JoinDiscordServer(
            user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
        )

    assert result.errors == [LINKED_MEANWHILE_MESSAGE]
    task.delay.assert_called_once_with(1234)
    assert User.objects.get(pk=training_ambassador.pk).discord_user_id == 999


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_refuses_another_discord_account_to_one_banned_from_the_server(
    httpx_mock, training_ambassador
):
    training_ambassador.discord_user_id = 999
    training_ambassador.save()
    httpx_mock.add_response(url=PREVIOUS_BAN_URL, json={"reason": None, "user": {"id": "999"}})

    result = JoinDiscordServer(
        user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
    )

    assert result.errors == [BANNED_MESSAGE]
    assert User.objects.get(pk=training_ambassador.pk).discord_user_id == 999


@pytest.mark.usefixtures("discord_identity")
def test_join_discord_server_refuses_her_while_discord_cannot_tell_whether_she_is_banned(
    httpx_mock, training_ambassador
):
    training_ambassador.discord_user_id = 999
    training_ambassador.save()
    httpx_mock.add_response(url=PREVIOUS_BAN_URL, status_code=503)

    result = JoinDiscordServer(
        user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
    )

    assert result.failure
    assert User.objects.get(pk=training_ambassador.pk).discord_user_id == 999
