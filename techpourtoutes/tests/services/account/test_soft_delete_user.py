import pytest
from django.core import mail

from techpourtoutes.models import Pro
from techpourtoutes.services.account.soft_delete_user import SoftDeleteUser


@pytest.mark.django_db
def test_soft_delete_user_deactivates_pro(pro):
    SoftDeleteUser(user=pro.user)

    pro.refresh_from_db()
    assert not pro.user.is_active


@pytest.mark.django_db
def test_soft_delete_user_sends_vous_confirmation_and_internal_notice_for_pro(pro):
    pro.user.jobirl_user_id = 12345
    pro.user.jobirl_user_token = "tok-abc"
    pro.save()

    SoftDeleteUser(user=pro.user)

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

    SoftDeleteUser(user=pro.user)

    assert len(mail.outbox) == 2
    confirmation, internal_notice = mail.outbox
    assert confirmation.to == ["alice@example.com"]
    assert internal_notice.subject == "Demande de suppression de données personnelles"


@pytest.mark.django_db
def test_soft_delete_user_sends_two_internal_notices_for_pro_with_jobirl_and_workshops(pro):
    pro.user.jobirl_user_id = 12345
    pro.user.jobirl_user_token = "tok-abc"
    pro.add_engagement(Pro.Engagement.WORKSHOPS)
    pro.save()

    SoftDeleteUser(user=pro.user)

    assert len(mail.outbox) == 3
    confirmation, jobirl_notice, latitudes_notice = mail.outbox
    assert confirmation.to == ["alice@example.com"]
    assert jobirl_notice.subject == "Demande de suppression de données personnelles"
    assert latitudes_notice.subject == "Demande de suppression de données personnelles"


@pytest.mark.django_db
def test_soft_delete_user_deactivates_beneficiary(beneficiary):
    SoftDeleteUser(user=beneficiary.user)

    beneficiary.refresh_from_db()
    assert not beneficiary.user.is_active


@pytest.mark.django_db
def test_soft_delete_user_sends_only_tu_confirmation_for_beneficiary(beneficiary):
    SoftDeleteUser(user=beneficiary.user)

    assert len(mail.outbox) == 1
    confirmation = mail.outbox[0]
    assert confirmation.to == ["jade@example.com"]
    assert "te confirmons" in confirmation.body
    assert "JobIRL" not in confirmation.body


@pytest.mark.django_db
def test_soft_delete_user_sends_internal_notice_for_beneficiary_with_jobirl_account(
    beneficiary,
):
    beneficiary.user.jobirl_user_id = 6789
    beneficiary.user.jobirl_user_token = "tok-xyz"
    beneficiary.save()

    SoftDeleteUser(user=beneficiary.user)

    assert len(mail.outbox) == 2
    confirmation, internal_notice = mail.outbox
    assert "te confirmons" in confirmation.body
    assert "JobIRL" in confirmation.body
    assert internal_notice.subject == "Demande de suppression de données personnelles"
