from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from techpourtoutes.models import TrainingAmbassador

pytestmark = pytest.mark.django_db

TASK = (
    "techpourtoutes.management.commands.sync_training_ambassadors_to_brevo."
    "upsert_brevo_contact_task"
)

brevo_ready = override_settings(BREVO_SYNC_ENABLED=True, BREVO_TRAINING_AMBASSADOR_LIST_ID=43)


@brevo_ready
def test_sync_enqueues_the_contact_of_every_training_ambassador_who_opted_in(
    training_ambassador, pro
):
    pro.brevo_sync_enabled = True
    pro.save()
    opted_out = TrainingAmbassador(
        username="zoe@example.com", email="zoe@example.com", first_name="Zoé", last_name="Roux"
    )
    opted_out.save()

    with patch(TASK) as task:
        call_command("sync_training_ambassadors_to_brevo")

    task.delay.assert_called_once_with(
        instance_pk=str(training_ambassador.pk), model_label="techpourtoutes.User"
    )


@override_settings(BREVO_SYNC_ENABLED=True, BREVO_TRAINING_AMBASSADOR_LIST_ID=0)
def test_sync_refuses_to_run_without_the_training_ambassador_list(training_ambassador):
    with patch(TASK) as task, pytest.raises(CommandError):
        call_command("sync_training_ambassadors_to_brevo")

    task.delay.assert_not_called()


@override_settings(BREVO_SYNC_ENABLED=False, BREVO_TRAINING_AMBASSADOR_LIST_ID=43)
def test_sync_refuses_to_run_while_brevo_sync_is_off(training_ambassador):
    with patch(TASK) as task, pytest.raises(CommandError):
        call_command("sync_training_ambassadors_to_brevo")

    task.delay.assert_not_called()
