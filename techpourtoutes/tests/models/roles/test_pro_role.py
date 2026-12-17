import pytest

from techpourtoutes.models import Pro


@pytest.mark.django_db
def test_pro_structure_name_optional(valid_pro_model_data):
    data = {**valid_pro_model_data, "email": "autre@example.com", "structure_name": ""}
    Pro(username="autre@example.com", **data).save()
    assert Pro.objects.filter(email="autre@example.com").exists()


@pytest.mark.django_db
def test_pro_engagements_defaults_to_empty_list(pro):
    assert Pro.objects.get(pk=pro.pk).engagements == []


def test_add_engagement_appends_new_engagement(valid_pro_model_data):
    pro = Pro(username="marie.dupont@example.com", **valid_pro_model_data)
    pro.add_engagement(Pro.Engagement.MENTOR)
    assert pro.engagements == ["mentor"]


def test_add_engagement_is_idempotent(valid_pro_model_data):
    pro = Pro(username="marie.dupont@example.com", **valid_pro_model_data)
    pro.add_engagement(Pro.Engagement.MENTOR)
    pro.add_engagement(Pro.Engagement.MENTOR)
    assert pro.engagements == ["mentor"]


@pytest.mark.django_db
def test_add_engagement_does_not_save(pro):
    pro.add_engagement(Pro.Engagement.SPONSOR)
    assert Pro.objects.get(pk=pro.pk).engagements == []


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
def test_an_admin_and_a_chargee_de_mission_are_event_moderators(pro, moderator_pro):
    assert moderator_pro.is_event_moderator
    pro.groups.clear()
    assert not pro.is_event_moderator
    pro.is_superuser = True
    assert pro.is_event_moderator


@pytest.mark.django_db
def test_default_event_organizer_is_blank_for_a_superuser(pro):
    pro.is_superuser = True

    assert pro.default_event_organizer == ""
