import hashlib
import uuid
import warnings
from datetime import date, timedelta
from urllib.parse import urlencode

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.deprecation import RemovedInDjango2028Warning

from techpourtoutes.models import (
    Beneficiary,
    ManifesteSignature,
    Pro,
    TrainingAmbassador,
    User,
)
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
        _save_user(email=pro.email.upper())


@pytest.mark.django_db
def test_issue_login_token_returns_plaintext_and_stores_hash(pro):
    plaintext = pro.issue_login_token()

    assert plaintext
    expected_hash = hashlib.sha256(plaintext.encode()).hexdigest()
    pro.refresh_from_db()
    assert pro.login_token_hash == expected_hash
    assert pro.login_token_hash != plaintext


@pytest.mark.django_db
def test_issue_login_token_sets_expiry_one_hour_ahead(pro):
    before = timezone.now()
    pro.issue_login_token()
    after = timezone.now()

    pro.refresh_from_db()
    assert before + timedelta(hours=1) - timedelta(seconds=5) <= pro.login_token_expires_at
    assert pro.login_token_expires_at <= after + timedelta(hours=1) + timedelta(seconds=5)


@pytest.mark.django_db
def test_issue_login_token_twice_overwrites_previous(pro):
    first = pro.issue_login_token()
    second = pro.issue_login_token()

    assert first != second
    pro.refresh_from_db()
    assert pro.login_token_hash == hashlib.sha256(second.encode()).hexdigest()


@pytest.mark.django_db
def test_consume_login_token_returns_user_and_clears_hash(pro):
    plaintext = pro.issue_login_token()

    consumed = User.consume_login_token(plaintext=plaintext)

    assert consumed is not None
    assert consumed.pk == pro.pk
    pro.refresh_from_db()
    assert pro.login_token_hash == ""
    assert pro.login_token_expires_at is None


@pytest.mark.django_db
def test_consume_login_token_returns_none_for_garbage():
    assert User.consume_login_token(plaintext="not-a-real-token") is None


@pytest.mark.django_db
def test_consume_login_token_returns_none_when_expired(pro):
    plaintext = pro.issue_login_token()
    pro.login_token_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()

    assert User.consume_login_token(plaintext=plaintext) is None


@pytest.mark.django_db
def test_consume_login_token_returns_none_on_second_use(pro):
    plaintext = pro.issue_login_token()
    assert User.consume_login_token(plaintext=plaintext) is not None
    assert User.consume_login_token(plaintext=plaintext) is None


@pytest.mark.django_db
def test_issue_login_code_stores_hash_and_resets_attempts(pro):
    pro.login_code_attempts = 3
    pro.save()

    code = pro.issue_login_code()

    assert len(code) == 6 and code.isdigit()
    pro.refresh_from_db()
    assert pro.login_code_hash == hashlib.sha256(code.encode()).hexdigest()
    assert pro.login_code_hash != code
    assert pro.login_code_attempts == 0
    assert pro.login_code_expires_at > timezone.now()


@pytest.mark.django_db
def test_issue_login_code_is_the_fixed_one_when_configured(pro):
    with override_settings(FIXED_VERIFICATION_CODE="111111"):
        assert pro.issue_login_code() == "111111"


@pytest.mark.django_db
def test_consume_login_code_returns_true_on_match(pro):
    code = pro.issue_login_code()

    assert pro.consume_login_code(code) is True


@pytest.mark.django_db
def test_consume_login_code_consumes_code_on_success(pro):
    code = pro.issue_login_code()

    assert pro.consume_login_code(code) is True

    fresh = User.objects.get(pk=pro.pk)
    assert fresh.login_code_hash == ""
    assert fresh.consume_login_code(code) is False


@pytest.mark.django_db
def test_consume_login_code_is_single_use_under_concurrent_verify(pro):
    code = pro.issue_login_code()
    first = User.objects.get(pk=pro.pk)
    second = User.objects.get(pk=pro.pk)

    results = [first.consume_login_code(code), second.consume_login_code(code)]

    assert results.count(True) == 1


@pytest.mark.django_db
def test_consume_login_code_wrong_increments_attempts(pro):
    pro.issue_login_code()

    assert pro.consume_login_code("000000") is False
    pro.refresh_from_db()
    assert pro.login_code_attempts == 1


@pytest.mark.django_db
def test_consume_login_code_false_when_no_code(pro):
    assert pro.consume_login_code("123456") is False


@pytest.mark.django_db
def test_consume_login_code_false_when_expired(pro):
    code = pro.issue_login_code()
    pro.login_code_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()

    assert pro.consume_login_code(code) is False


@pytest.mark.django_db
def test_consume_login_code_false_when_locked(pro):
    code = pro.issue_login_code()
    pro.login_code_attempts = VERIFICATION_CODE_MAX_ATTEMPTS
    pro.save()

    assert pro.consume_login_code(code) is False


@pytest.mark.django_db
def test_consume_login_code_clears_code_on_final_wrong_attempt(pro):
    pro.issue_login_code()
    pro.login_code_attempts = VERIFICATION_CODE_MAX_ATTEMPTS - 1
    pro.save()

    assert pro.consume_login_code("000000") is False
    pro.refresh_from_db()
    assert pro.login_code_hash == ""


@pytest.mark.django_db
def test_set_email_change_code_stores_hash_and_resets_attempts(pro):
    pro.email_change_attempts = 3
    pro.save()

    code = pro.set_email_change_code()

    assert code
    assert len(code) == 6 and code.isdigit()
    pro.refresh_from_db()
    assert pro.email_change_code_hash == hashlib.sha256(code.encode()).hexdigest()
    assert pro.email_change_code_hash != code
    assert pro.email_change_attempts == 0


@pytest.mark.django_db
def test_consume_email_change_code_returns_true_on_match(pro):
    code = pro.set_email_change_code()

    assert pro.consume_email_change_code(code) is True


@pytest.mark.django_db
def test_consume_email_change_code_consumes_code_on_success(pro):
    code = pro.set_email_change_code()

    assert pro.consume_email_change_code(code) is True

    fresh = User.objects.get(pk=pro.pk)
    assert fresh.email_change_code_hash == ""
    assert fresh.consume_email_change_code(code) is False


@pytest.mark.django_db
def test_consume_email_change_code_is_single_use_under_concurrent_verify(pro):
    code = pro.set_email_change_code()
    first = User.objects.get(pk=pro.pk)
    second = User.objects.get(pk=pro.pk)

    results = [first.consume_email_change_code(code), second.consume_email_change_code(code)]

    assert results.count(True) == 1


@pytest.mark.django_db
def test_consume_email_change_code_wrong_increments_attempts(pro):
    pro.set_email_change_code()

    assert pro.consume_email_change_code("000000") is False
    pro.refresh_from_db()
    assert pro.email_change_attempts == 1


@pytest.mark.django_db
def test_consume_email_change_code_false_when_no_code(pro):
    assert pro.consume_email_change_code("123456") is False


@pytest.mark.django_db
def test_consume_email_change_code_false_when_locked(pro):
    code = pro.set_email_change_code()
    pro.email_change_attempts = VERIFICATION_CODE_MAX_ATTEMPTS
    pro.save()

    assert pro.consume_email_change_code(code) is False


@pytest.mark.django_db
def test_consume_email_change_code_false_when_expired(pro):
    code = pro.set_email_change_code()
    pro.email_change_code_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()

    assert pro.consume_email_change_code(code) is False


@pytest.mark.django_db
def test_apply_email_change_updates_email_and_username_and_clears(pro):
    pro.set_email_change_code()

    pro.apply_email_change("nouvelle@example.com")

    pro.refresh_from_db()
    assert pro.email == "nouvelle@example.com"
    assert pro.username == "nouvelle@example.com"
    assert pro.email_change_code_hash == ""
    assert pro.email_change_attempts == 0


@pytest.mark.django_db
def test_email_change_token_round_trip(pro):
    token = pro.issue_email_change_token("nouvelle@example.com", "current")

    assert pro.read_email_change_token(token) == {
        "user_pk": str(pro.pk),
        "new_email": "nouvelle@example.com",
        "stage": "current",
    }


@pytest.mark.django_db
def test_read_email_change_token_rejects_tampered_token(pro):
    token = pro.issue_email_change_token("nouvelle@example.com", "current")

    assert pro.read_email_change_token(token + "x") is None


@pytest.mark.django_db
def test_read_email_change_token_rejects_other_user(pro, inactive_user):
    token = pro.issue_email_change_token("nouvelle@example.com", "current")

    assert inactive_user.read_email_change_token(token) is None


@pytest.mark.django_db
def test_update_email_verification_url_carries_token(pro):

    token = pro.issue_email_change_token("nouvelle@example.com", "current")
    url = pro.update_email_verification_url(token)

    assert url.startswith(reverse("show_user_email_verification"))
    assert urlencode({"token": token}) in url


# ------------------- validation -------------------


@pytest.mark.django_db
@pytest.mark.parametrize("invalid", [{"email": "not-an-email"}, {"postal_code": "123"}])
def test_save_rejects_an_invalid_field(invalid):
    valid = {"email": "zoe@example.com", "first_name": "Zoé", "last_name": "Roux"}
    user = User(username="zoe@example.com", **(valid | invalid))
    user.set_unusable_password()

    with pytest.raises(ValidationError) as error:
        user.save()

    assert set(error.value.message_dict) == set(invalid)


@pytest.mark.django_db
def test_her_phone_is_optional(pro):
    pro.phone = ""
    pro.save()

    assert User.objects.get(pk=pro.pk).phone == ""


# ------------------- soft delete -------------------


@pytest.mark.django_db
def test_soft_delete_anonymizes_her_account_but_keeps_what_describes_no_one(pro):
    original_pk = pro.pk
    pro.faveod_id = 4242
    pro.discord_user_id = 1234
    pro.birth_date = date(1990, 5, 2)
    pro.save()
    original_structure_type = pro.structure_type
    original_engagements = pro.engagements
    original_postal_code = pro.postal_code
    original_structure_name = pro.structure_name
    original_civility = pro.civility
    original_job_title = pro.job_title

    pro.soft_delete()
    pro.refresh_from_db()

    assert not pro.is_active
    assert not pro.has_usable_password()
    assert pro.first_name == "Prénom"
    assert pro.last_name == "Nom"
    assert pro.username == f"deleted_{original_pk}"
    assert pro.email == f"deleted_{original_pk}@deleted.local"
    assert pro.login_token_hash == ""
    assert pro.login_token_expires_at is None
    assert not pro.brevo_sync_enabled

    assert pro.phone == ""
    assert pro.birth_date is None
    assert pro.faveod_id is None
    assert pro.discord_user_id is None
    assert pro.jobirl_user_id is None
    assert pro.jobirl_user_token == ""

    assert pro.structure_type == original_structure_type
    assert pro.engagements == original_engagements
    assert pro.postal_code == original_postal_code
    assert pro.structure_name == original_structure_name
    assert pro.civility == original_civility
    assert pro.job_title == original_job_title


# ------------------- roles -------------------

_ROLES = [
    (Pro, "is_pro"),
    (TrainingAmbassador, "is_training_ambassador"),
    (Beneficiary, "is_beneficiary"),
]


def _account(model):
    account = model(
        username="zoe@example.com", email="zoe@example.com", first_name="Zoé", last_name="Roux"
    )
    account.save()
    return account


@pytest.mark.django_db
@pytest.mark.parametrize("model, flag", _ROLES)
def test_an_account_created_with_a_role_is_passwordless_and_flagged(model, flag):
    account = _account(model)

    assert getattr(User.objects.get(pk=account.pk), flag)
    assert not account.has_usable_password()


@pytest.mark.django_db
def test_a_training_ambassador_is_created_with_her_request_awaiting_the_team():
    assert (
        User.objects.get(pk=_account(TrainingAmbassador).pk).training_ambassador_status
        == User.TrainingAmbassadorStatus.PENDING
    )


@pytest.mark.django_db
def test_a_beneficiary_is_created_madame():
    assert _account(Beneficiary).civility == User.Civility.MADAME


@pytest.mark.django_db
@pytest.mark.parametrize("model, flag", _ROLES)
def test_saving_an_account_with_a_role_again_keeps_her_password(model, flag):
    account = _account(model)
    account.set_password("s3cret-pass")
    account.save()

    account.save()

    assert account.check_password("s3cret-pass")


@pytest.mark.django_db
@pytest.mark.parametrize("model, flag", _ROLES)
def test_a_role_holds_her_accounts_only_the_active_ones_unless_told_otherwise(
    model, flag, pro, training_ambassador, beneficiary
):
    holder = model.all_objects.get()
    deactivated = _account(model)
    deactivated.soft_delete()

    assert list(model.objects.all()) == [holder]
    assert set(model.all_objects.all()) == {holder, deactivated}


@pytest.mark.django_db
def test_an_account_may_hold_several_roles(pro):
    pro.is_beneficiary = True
    pro.save()

    assert Beneficiary.objects.get(pk=pro.pk) == Pro.objects.get(pk=pro.pk)


@pytest.mark.django_db
def test_soft_delete_deletes_the_manifeste_signature_of_her_address(pro, sign_manifeste):
    sign_manifeste(pro.email)

    pro.soft_delete()

    assert not ManifesteSignature.objects.exists()
