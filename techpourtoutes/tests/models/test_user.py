import hashlib
import uuid
import warnings
from datetime import timedelta
from urllib.parse import urlencode

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.deprecation import RemovedInDjango2028Warning

from techpourtoutes.models import User
from techpourtoutes.models.user import VERIFICATION_CODE_MAX_ATTEMPTS


@pytest.mark.django_db
def test_user_has_uuid_pk():
    user = User.objects.create_user(
        username="test@example.com",
        email="test@example.com",
        first_name="Test",
        last_name="User",
    )
    assert isinstance(user.pk, uuid.UUID)


def test_user_full_name_shouts_the_last_name():
    user = User(first_name="Ada", last_name="Lovelace")

    assert user.full_name == "Ada LOVELACE"


@pytest.mark.django_db
def test_loading_a_user_raises_no_deprecation_warning(pro):
    with warnings.catch_warnings():
        warnings.simplefilter("error", RemovedInDjango2028Warning)
        User.objects.get(pk=pro.pk)


def _save_user(**fields):
    user = User(first_name="Alice", last_name="Martin", **fields)
    user.set_unusable_password()
    user.save()
    user.refresh_from_db()
    return user


@pytest.mark.django_db
def test_save_lowercases_the_email():
    assert _save_user(email="Alice@Example.COM").email == "alice@example.com"


@pytest.mark.django_db
def test_save_lowercases_the_username_derived_from_the_email():
    assert _save_user(email="Alice@Example.COM").username == "alice@example.com"


@pytest.mark.django_db
def test_save_lowercases_an_explicit_username():
    """The unique constraint sits on username, so it must not keep a case of its own."""
    user = _save_user(username="Alice@Example.COM", email="Alice@Example.COM")

    assert user.username == "alice@example.com"


@pytest.mark.django_db
def test_saving_a_case_variant_of_an_existing_email_is_rejected(pro):
    with pytest.raises(ValidationError):
        _save_user(email=pro.user.email.upper())


@pytest.mark.django_db
def test_issue_login_token_returns_plaintext_and_stores_hash(pro):
    plaintext = pro.user.issue_login_token()

    assert plaintext
    expected_hash = hashlib.sha256(plaintext.encode()).hexdigest()
    pro.refresh_from_db()
    assert pro.user.login_token_hash == expected_hash
    assert pro.user.login_token_hash != plaintext


@pytest.mark.django_db
def test_issue_login_token_sets_expiry_one_hour_ahead(pro):
    before = timezone.now()
    pro.user.issue_login_token()
    after = timezone.now()

    pro.refresh_from_db()
    assert before + timedelta(hours=1) - timedelta(seconds=5) <= pro.user.login_token_expires_at
    assert pro.user.login_token_expires_at <= after + timedelta(hours=1) + timedelta(seconds=5)


@pytest.mark.django_db
def test_issue_login_token_twice_overwrites_previous(pro):
    first = pro.user.issue_login_token()
    second = pro.user.issue_login_token()

    assert first != second
    pro.refresh_from_db()
    assert pro.user.login_token_hash == hashlib.sha256(second.encode()).hexdigest()


@pytest.mark.django_db
def test_consume_login_token_returns_user_and_clears_hash(pro):
    plaintext = pro.user.issue_login_token()

    consumed = User.consume_login_token(plaintext=plaintext)

    assert consumed is not None
    assert consumed.pk == pro.pk
    pro.refresh_from_db()
    assert pro.user.login_token_hash == ""
    assert pro.user.login_token_expires_at is None


@pytest.mark.django_db
def test_consume_login_token_returns_none_for_garbage():
    assert User.consume_login_token(plaintext="not-a-real-token") is None


@pytest.mark.django_db
def test_consume_login_token_returns_none_when_expired(pro):
    plaintext = pro.user.issue_login_token()
    pro.user.login_token_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()

    assert User.consume_login_token(plaintext=plaintext) is None


@pytest.mark.django_db
def test_consume_login_token_returns_none_on_second_use(pro):
    plaintext = pro.user.issue_login_token()
    assert User.consume_login_token(plaintext=plaintext) is not None
    assert User.consume_login_token(plaintext=plaintext) is None


@pytest.mark.django_db
def test_issue_login_code_stores_hash_and_resets_attempts(pro):
    pro.user.login_code_attempts = 3
    pro.save()

    code = pro.user.issue_login_code()

    assert len(code) == 6 and code.isdigit()
    pro.refresh_from_db()
    assert pro.user.login_code_hash == hashlib.sha256(code.encode()).hexdigest()
    assert pro.user.login_code_hash != code
    assert pro.user.login_code_attempts == 0
    assert pro.user.login_code_expires_at > timezone.now()


@pytest.mark.django_db
def test_issue_login_code_is_the_fixed_one_when_configured(pro):
    with override_settings(FIXED_VERIFICATION_CODE="111111"):
        assert pro.user.issue_login_code() == "111111"


@pytest.mark.django_db
def test_consume_login_code_returns_true_on_match(pro):
    code = pro.user.issue_login_code()

    assert pro.user.consume_login_code(code) is True


@pytest.mark.django_db
def test_consume_login_code_consumes_code_on_success(pro):
    code = pro.user.issue_login_code()

    assert pro.user.consume_login_code(code) is True

    fresh = User.objects.get(pk=pro.pk)
    assert fresh.login_code_hash == ""
    assert fresh.consume_login_code(code) is False


@pytest.mark.django_db
def test_consume_login_code_is_single_use_under_concurrent_verify(pro):
    code = pro.user.issue_login_code()
    first = User.objects.get(pk=pro.pk)
    second = User.objects.get(pk=pro.pk)

    results = [first.consume_login_code(code), second.consume_login_code(code)]

    assert results.count(True) == 1


@pytest.mark.django_db
def test_consume_login_code_wrong_increments_attempts(pro):
    pro.user.issue_login_code()

    assert pro.user.consume_login_code("000000") is False
    pro.refresh_from_db()
    assert pro.user.login_code_attempts == 1


@pytest.mark.django_db
def test_consume_login_code_false_when_no_code(pro):
    assert pro.user.consume_login_code("123456") is False


@pytest.mark.django_db
def test_consume_login_code_false_when_expired(pro):
    code = pro.user.issue_login_code()
    pro.user.login_code_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()

    assert pro.user.consume_login_code(code) is False


@pytest.mark.django_db
def test_consume_login_code_false_when_locked(pro):
    code = pro.user.issue_login_code()
    pro.user.login_code_attempts = VERIFICATION_CODE_MAX_ATTEMPTS
    pro.save()

    assert pro.user.consume_login_code(code) is False


@pytest.mark.django_db
def test_consume_login_code_clears_code_on_final_wrong_attempt(pro):
    pro.user.issue_login_code()
    pro.user.login_code_attempts = VERIFICATION_CODE_MAX_ATTEMPTS - 1
    pro.save()

    assert pro.user.consume_login_code("000000") is False
    pro.refresh_from_db()
    assert pro.user.login_code_hash == ""


@pytest.mark.django_db
def test_set_email_change_code_stores_hash_and_resets_attempts(pro):
    pro.user.email_change_attempts = 3
    pro.save()

    code = pro.user.set_email_change_code()

    assert code
    assert len(code) == 6 and code.isdigit()
    pro.refresh_from_db()
    assert pro.user.email_change_code_hash == hashlib.sha256(code.encode()).hexdigest()
    assert pro.user.email_change_code_hash != code
    assert pro.user.email_change_attempts == 0


@pytest.mark.django_db
def test_consume_email_change_code_returns_true_on_match(pro):
    code = pro.user.set_email_change_code()

    assert pro.user.consume_email_change_code(code) is True


@pytest.mark.django_db
def test_consume_email_change_code_consumes_code_on_success(pro):
    code = pro.user.set_email_change_code()

    assert pro.user.consume_email_change_code(code) is True

    fresh = User.objects.get(pk=pro.pk)
    assert fresh.email_change_code_hash == ""
    assert fresh.consume_email_change_code(code) is False


@pytest.mark.django_db
def test_consume_email_change_code_is_single_use_under_concurrent_verify(pro):
    code = pro.user.set_email_change_code()
    first = User.objects.get(pk=pro.pk)
    second = User.objects.get(pk=pro.pk)

    results = [first.consume_email_change_code(code), second.consume_email_change_code(code)]

    assert results.count(True) == 1


@pytest.mark.django_db
def test_consume_email_change_code_wrong_increments_attempts(pro):
    pro.user.set_email_change_code()

    assert pro.user.consume_email_change_code("000000") is False
    pro.refresh_from_db()
    assert pro.user.email_change_attempts == 1


@pytest.mark.django_db
def test_consume_email_change_code_false_when_no_code(pro):
    assert pro.user.consume_email_change_code("123456") is False


@pytest.mark.django_db
def test_consume_email_change_code_false_when_locked(pro):
    code = pro.user.set_email_change_code()
    pro.user.email_change_attempts = VERIFICATION_CODE_MAX_ATTEMPTS
    pro.save()

    assert pro.user.consume_email_change_code(code) is False


@pytest.mark.django_db
def test_consume_email_change_code_false_when_expired(pro):
    code = pro.user.set_email_change_code()
    pro.user.email_change_code_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()

    assert pro.user.consume_email_change_code(code) is False


@pytest.mark.django_db
def test_apply_email_change_updates_email_and_username_and_clears(pro):
    pro.user.set_email_change_code()

    pro.user.apply_email_change("nouvelle@example.com")

    pro.refresh_from_db()
    assert pro.user.email == "nouvelle@example.com"
    assert pro.user.username == "nouvelle@example.com"
    assert pro.user.email_change_code_hash == ""
    assert pro.user.email_change_attempts == 0


@pytest.mark.django_db
def test_email_change_token_round_trip(pro):
    token = pro.user.issue_email_change_token("nouvelle@example.com", "current")

    assert pro.user.read_email_change_token(token) == {
        "user_pk": str(pro.pk),
        "new_email": "nouvelle@example.com",
        "stage": "current",
    }


@pytest.mark.django_db
def test_read_email_change_token_rejects_tampered_token(pro):
    token = pro.user.issue_email_change_token("nouvelle@example.com", "current")

    assert pro.user.read_email_change_token(token + "x") is None


@pytest.mark.django_db
def test_read_email_change_token_rejects_other_user(pro, inactive_user):
    token = pro.user.issue_email_change_token("nouvelle@example.com", "current")

    assert inactive_user.read_email_change_token(token) is None


@pytest.mark.django_db
def test_update_email_verification_url_carries_token(pro):

    token = pro.user.issue_email_change_token("nouvelle@example.com", "current")
    url = pro.user.update_email_verification_url(token)

    assert url.startswith(reverse("show_user_email_verification"))
    assert urlencode({"token": token}) in url
