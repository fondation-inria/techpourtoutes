import pytest
from django.core.exceptions import ValidationError

from techpourtoutes.models import Pro
from techpourtoutes.tests.accounts import build_pro


@pytest.mark.django_db
def test_pro_save_sets_unusable_password(valid_pro_model_data):
    pro = build_pro(username="marie.dupont@example.com", **valid_pro_model_data)
    pro.save()
    assert not pro.user.has_usable_password()


@pytest.mark.django_db
def test_pro_creation_saves_all_fields(valid_pro_model_data):
    build_pro(username="marie.dupont@example.com", **valid_pro_model_data).save()

    saved = Pro.objects.get(user__email="marie.dupont@example.com")
    assert saved.user.phone.national_number == 612345678
    assert saved.structure_type == "company"


@pytest.mark.django_db
def test_pro_structure_name_optional(valid_pro_model_data):
    data = {**valid_pro_model_data, "email": "autre@example.com", "structure_name": ""}
    build_pro(username="autre@example.com", **data).save()
    assert Pro.objects.filter(user__email="autre@example.com").exists()


@pytest.mark.django_db
def test_pro_save_raises_if_invalid(valid_pro_model_data):
    data = {**valid_pro_model_data, "email": "not-an-email"}
    pro = build_pro(username="bad@example.com", **data)
    with pytest.raises(ValidationError):
        pro.save()


@pytest.mark.django_db
def test_pro_engagements_defaults_to_empty_list(valid_pro_model_data):
    build_pro(username="marie.dupont@example.com", **valid_pro_model_data).save()
    saved = Pro.objects.get(user__email="marie.dupont@example.com")
    assert saved.engagements == []


@pytest.mark.django_db
def test_pro_rejects_invalid_postal_code(valid_pro_model_data):
    data = {**valid_pro_model_data, "email": "badcp@example.com", "postal_code": "123"}
    with pytest.raises(ValidationError):
        build_pro(username="badcp@example.com", **data).save()


@pytest.mark.django_db
def test_add_engagement_appends_new_engagement(valid_pro_model_data):
    pro = build_pro(username="marie.dupont@example.com", **valid_pro_model_data)
    pro.add_engagement(Pro.Engagement.MENTOR)
    assert pro.engagements == ["mentor"]


@pytest.mark.django_db
def test_add_engagement_is_idempotent(valid_pro_model_data):
    pro = build_pro(username="marie.dupont@example.com", **valid_pro_model_data)
    pro.add_engagement(Pro.Engagement.MENTOR)
    pro.add_engagement(Pro.Engagement.MENTOR)
    assert pro.engagements == ["mentor"]


@pytest.mark.django_db
def test_add_engagement_does_not_save(valid_pro_model_data):
    pro = build_pro(username="marie.dupont@example.com", **valid_pro_model_data)
    pro.save()
    pro.add_engagement(Pro.Engagement.SPONSOR)
    assert Pro.objects.get(pk=pro.pk).engagements == []


@pytest.mark.django_db
def test_pro_phone_is_optional(valid_pro_model_data):
    data = {**valid_pro_model_data, "email": "sansinfos@example.com", "phone": ""}
    build_pro(username="sansinfos@example.com", **data).save()

    assert Pro.objects.get(user__email="sansinfos@example.com").user.phone == ""


@pytest.mark.django_db
def test_soft_delete_anonymizes_expected_fields(pro):
    original_pk = pro.pk
    pro.user.faveod_id = 4242
    pro.save()
    original_structure_type = pro.structure_type
    original_engagements = pro.engagements
    original_postal_code = pro.user.postal_code
    original_structure_name = pro.structure_name
    original_civility = pro.user.civility
    original_job_title = pro.job_title

    pro.soft_delete()
    pro.refresh_from_db()

    assert not pro.user.is_active
    assert not pro.user.has_usable_password()
    assert pro.user.first_name == "Prénom"
    assert pro.user.last_name == "Nom"
    assert pro.user.username == f"deleted_{original_pk}"
    assert pro.user.email == f"deleted_{original_pk}@deleted.local"
    assert pro.user.login_token_hash == ""
    assert pro.user.login_token_expires_at is None
    assert not pro.user.brevo_sync_enabled

    assert pro.user.phone == ""
    assert pro.user.faveod_id is None
    assert pro.user.jobirl_user_id is None
    assert pro.user.jobirl_user_token == ""

    assert pro.structure_type == original_structure_type
    assert pro.engagements == original_engagements
    assert pro.user.postal_code == original_postal_code
    assert pro.structure_name == original_structure_name
    assert pro.user.civility == original_civility
    assert pro.job_title == original_job_title


@pytest.mark.django_db
def test_pro_saves_a_structure_type(pro):
    pro.structure_type = Pro.StructureType.ASSOCIATION
    pro.save()
    assert Pro.objects.get(pk=pro.pk).structure_type == "association"


@pytest.mark.django_db
def test_pro_may_mobilize_her_structure(pro):
    pro.add_engagement(Pro.Engagement.MOBILIZE_STRUCTURE)
    pro.save()
    assert Pro.objects.get(pk=pro.pk).engagements == ["mobilize_structure"]


@pytest.mark.parametrize(
    "engagements, expected",
    [
        ([], True),
        ([Pro.Engagement.TRAINING_AMBASSADOR], True),
        ([Pro.Engagement.MENTOR], False),
        ([Pro.Engagement.TRAINING_AMBASSADOR, Pro.Engagement.WORKSHOPS], False),
    ],
)
def test_may_be_training_ambassador_unless_another_engagement_was_taken(engagements, expected):
    assert build_pro(engagements=engagements).may_be_training_ambassador is expected


@pytest.mark.django_db
def test_default_event_organizer_is_her_structure_name(pro):
    assert pro.default_event_organizer == "Inria"


@pytest.mark.django_db
def test_default_event_organizer_is_blank_without_a_structure_name(pro):
    pro.structure_name = ""

    assert pro.default_event_organizer == ""


@pytest.mark.django_db
def test_default_event_organizer_is_blank_for_an_event_moderator(moderator_pro):
    """A Chargée de mission proposes events on behalf of others: her structure is not theirs."""
    assert moderator_pro.default_event_organizer == ""


@pytest.mark.django_db
def test_default_event_organizer_is_blank_for_a_superuser(pro):
    pro.user.is_superuser = True

    assert pro.default_event_organizer == ""


@pytest.mark.django_db
def test_objects_leave_out_a_soft_deleted_pro_that_all_objects_still_hold(pro):
    pro.soft_delete()

    assert not Pro.objects.filter(pk=pro.pk).exists()
    assert Pro.all_objects.filter(pk=pro.pk).exists()
