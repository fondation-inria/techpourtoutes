import pytest

from techpourtoutes.forms import UserEmailChangeForm


@pytest.mark.django_db
def test_change_email_form_accepts_new_valid_email(pro):
    form = UserEmailChangeForm(data={"email": "nouvelle@example.com"}, user=pro.user)
    assert form.is_valid(), form.errors


@pytest.mark.django_db
def test_change_email_form_rejects_current_email(pro):
    form = UserEmailChangeForm(data={"email": pro.user.email.upper()}, user=pro.user)
    assert not form.is_valid()
    assert "email" in form.errors


@pytest.mark.django_db
def test_change_email_form_rejects_email_used_by_another_account(pro, inactive_user):
    form = UserEmailChangeForm(data={"email": inactive_user.email}, user=pro.user)
    assert not form.is_valid()
    assert "email" in form.errors
