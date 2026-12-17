from unittest.mock import patch

import pytest
from django.core import mail

from techpourtoutes.models import User
from techpourtoutes.services.training_ambassador.moderate_training_ambassador import (
    ModerateTrainingAmbassador,
)

pytestmark = pytest.mark.django_db

Status = User.TrainingAmbassadorStatus


@pytest.fixture
def candidate(training_ambassador):
    training_ambassador.training_ambassador_status = Status.PENDING
    training_ambassador.save()
    return training_ambassador


@pytest.mark.parametrize(
    "status, subject",
    [
        (Status.APPROVED, "Tu es désormais ambassadrice étudiante"),
        (Status.REJECTED, "Ta demande pour devenir ambassadrice étudiante"),
    ],
)
def test_saves_the_decision_and_tells_her(candidate, status, subject):
    candidate.is_beneficiary = True

    ModerateTrainingAmbassador(training_ambassador=candidate, status=status)

    assert User.objects.get(pk=candidate.pk).training_ambassador_status == status
    (message,) = mail.outbox
    assert message.to == [candidate.email]
    assert message.subject == subject


def test_tells_her_nothing_when_her_request_is_put_back_to_pending(training_ambassador):
    ModerateTrainingAmbassador(training_ambassador=training_ambassador, status=Status.PENDING)

    assert User.objects.get(pk=training_ambassador.pk).training_ambassador_status == Status.PENDING
    assert mail.outbox == []


def test_a_decision_taken_meanwhile_wins(candidate):
    """She was seen pending, but another member of the team decided in between."""
    User.objects.filter(pk=candidate.pk).update(training_ambassador_status=Status.APPROVED)

    result = ModerateTrainingAmbassador(training_ambassador=candidate, status=Status.REJECTED)

    assert result.failure
    assert result.errors == ["Cette demande a été validée entre-temps."]
    assert User.objects.get(pk=candidate.pk).training_ambassador_status == Status.APPROVED
    assert candidate.training_ambassador_status == Status.APPROVED
    assert mail.outbox == []


REMOVAL_TASK = (
    "techpourtoutes.services.training_ambassador.moderate_training_ambassador"
    ".remove_discord_guild_member_task"
)


@pytest.mark.parametrize("status", [Status.PENDING, Status.REJECTED])
def test_removes_from_the_discord_server_an_ambassador_who_loses_her_approval(
    training_ambassador, django_capture_on_commit_callbacks, status
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        ModerateTrainingAmbassador(training_ambassador=training_ambassador, status=status)

    task.delay.assert_called_once_with(1234)
    assert User.objects.get(pk=training_ambassador.pk).discord_user_id is None


def test_leaves_discord_alone_for_an_ambassador_who_never_joined_the_server(
    training_ambassador, django_capture_on_commit_callbacks
):
    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        ModerateTrainingAmbassador(training_ambassador=training_ambassador, status=Status.REJECTED)

    task.delay.assert_not_called()


def test_leaves_discord_alone_when_a_decision_taken_meanwhile_wins(
    training_ambassador, django_capture_on_commit_callbacks
):
    """She was seen approved, but another member of the team had already rejected her."""
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()
    User.objects.filter(pk=training_ambassador.pk).update(
        training_ambassador_status=Status.REJECTED
    )

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        ModerateTrainingAmbassador(training_ambassador=training_ambassador, status=Status.PENDING)

    task.delay.assert_not_called()


def test_keeps_on_discord_an_ambassador_approved_again(
    training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        ModerateTrainingAmbassador(training_ambassador=training_ambassador, status=Status.APPROVED)

    task.delay.assert_not_called()
    assert User.objects.get(pk=training_ambassador.pk).discord_user_id == 1234


def test_removes_from_discord_the_account_she_linked_while_her_page_was_open(
    training_ambassador, django_capture_on_commit_callbacks
):
    User.objects.filter(pk=training_ambassador.pk).update(discord_user_id=1234)

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        ModerateTrainingAmbassador(training_ambassador=training_ambassador, status=Status.REJECTED)

    task.delay.assert_called_once_with(1234)
    assert User.objects.get(pk=training_ambassador.pk).discord_user_id is None
