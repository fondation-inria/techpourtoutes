from unittest.mock import patch

import pytest
from django.core import mail

from techpourtoutes.models import Pro, User
from techpourtoutes.services.account.soft_delete_user import SoftDeleteUser


@pytest.mark.django_db
def test_soft_delete_user_deactivates_pro(pro):
    SoftDeleteUser(user=pro)

    pro.refresh_from_db()
    assert not pro.is_active


@pytest.mark.django_db
def test_soft_delete_user_sends_vous_confirmation_and_internal_notice_for_pro(pro):
    pro.jobirl_user_id = 12345
    pro.jobirl_user_token = "tok-abc"
    pro.save()

    SoftDeleteUser(user=pro)

    assert len(mail.outbox) == 2
    confirmation, internal_notice = mail.outbox
    assert confirmation.to == ["alice@example.com"]
    assert "vous confirmons" in confirmation.body
    assert "JobIRL" in confirmation.body
    assert internal_notice.subject == "Demande de suppression de données personnelles"


@pytest.mark.django_db
def test_soft_delete_user_sends_internal_notice_for_pro_with_workshops_engagement(pro):
    pro.add_engagement(Pro.Engagement.WORKSHOPS)
    pro.save()

    SoftDeleteUser(user=pro)

    assert len(mail.outbox) == 2
    confirmation, internal_notice = mail.outbox
    assert confirmation.to == ["alice@example.com"]
    assert internal_notice.subject == "Demande de suppression de données personnelles"


@pytest.mark.django_db
def test_soft_delete_user_sends_two_internal_notices_for_pro_with_jobirl_and_workshops(pro):
    pro.jobirl_user_id = 12345
    pro.jobirl_user_token = "tok-abc"
    pro.add_engagement(Pro.Engagement.WORKSHOPS)
    pro.save()

    SoftDeleteUser(user=pro)

    assert len(mail.outbox) == 3
    confirmation, jobirl_notice, latitudes_notice = mail.outbox
    assert confirmation.to == ["alice@example.com"]
    assert jobirl_notice.subject == "Demande de suppression de données personnelles"
    assert latitudes_notice.subject == "Demande de suppression de données personnelles"


@pytest.mark.django_db
def test_soft_delete_user_deactivates_beneficiary(beneficiary):
    SoftDeleteUser(user=beneficiary)

    beneficiary.refresh_from_db()
    assert not beneficiary.is_active


@pytest.mark.django_db
def test_soft_delete_user_sends_only_tu_confirmation_for_beneficiary(beneficiary):
    SoftDeleteUser(user=beneficiary)

    assert len(mail.outbox) == 1
    confirmation = mail.outbox[0]
    assert confirmation.to == ["jade@example.com"]
    assert "te confirmons" in confirmation.body
    assert "JobIRL" not in confirmation.body


@pytest.mark.django_db
def test_soft_delete_user_sends_internal_notice_for_beneficiary_with_jobirl_account(
    beneficiary,
):
    beneficiary.jobirl_user_id = 6789
    beneficiary.jobirl_user_token = "tok-xyz"
    beneficiary.save()

    SoftDeleteUser(user=beneficiary)

    assert len(mail.outbox) == 2
    confirmation, internal_notice = mail.outbox
    assert "te confirmons" in confirmation.body
    assert "JobIRL" in confirmation.body
    assert internal_notice.subject == "Demande de suppression de données personnelles"


@pytest.mark.django_db
def test_soft_delete_user_removes_her_from_the_discord_server_once_committed(
    training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()

    with patch(
        "techpourtoutes.services.account.soft_delete_user.remove_discord_guild_member_task"
    ) as task:
        with django_capture_on_commit_callbacks(execute=True):
            SoftDeleteUser(user=training_ambassador)

    task.delay.assert_called_once_with(1234)


@pytest.mark.django_db
def test_soft_delete_user_schedules_the_discord_removal_once_her_link_is_gone(training_ambassador):
    """Outside a transaction, on_commit runs at once: the removal task, which leaves alone a
    Discord account still linked to someone, must only be scheduled once hers is unlinked."""
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()
    still_linked_when_scheduled = []

    with (
        patch(
            "techpourtoutes.services.account.soft_delete_user.transaction.on_commit"
        ) as on_commit,
        patch(
            "techpourtoutes.services.account.soft_delete_user.remove_discord_guild_member_task"
        ) as task,
    ):
        on_commit.side_effect = lambda callback: callback()
        task.delay.side_effect = lambda discord_user_id: still_linked_when_scheduled.append(
            User.all_objects.filter(discord_user_id=discord_user_id).exists()
        )
        SoftDeleteUser(user=training_ambassador)

    assert still_linked_when_scheduled == [False]


@pytest.mark.django_db
def test_soft_delete_user_leaves_discord_alone_for_an_account_never_linked(
    training_ambassador, django_capture_on_commit_callbacks
):
    with patch(
        "techpourtoutes.services.account.soft_delete_user.remove_discord_guild_member_task"
    ) as task:
        with django_capture_on_commit_callbacks(execute=True):
            SoftDeleteUser(user=training_ambassador)

    task.delay.assert_not_called()
