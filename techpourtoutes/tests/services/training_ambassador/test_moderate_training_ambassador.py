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
