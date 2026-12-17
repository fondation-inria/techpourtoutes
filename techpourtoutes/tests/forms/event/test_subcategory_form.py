import pytest

from techpourtoutes.forms.event import EventSubcategoryForm
from techpourtoutes.models import Event

from ...models.test_event import build_event

SALON = {"subcategory": Event.Subcategory.SALON}


def test_a_listed_subcategory_is_stored_as_its_key():
    form = EventSubcategoryForm(data={"subcategory": Event.Subcategory.HACKATHON})

    assert form.is_valid()
    assert form.resolved_subcategory == "hackathon"


def test_the_other_subcategory_is_stored_as_the_free_text():
    """ "Autre" is a prompt, not a value: what the user typed is what gets saved."""
    form = EventSubcategoryForm(
        data={
            "subcategory": Event.Subcategory.OTHER,
            "subcategory_other": "Rencontre entre elles",
        }
    )

    assert form.is_valid()
    assert form.resolved_subcategory == "Rencontre entre elles"


def test_the_other_subcategory_free_text_is_capped_at_22_characters():
    form = EventSubcategoryForm(
        data={
            "subcategory": Event.Subcategory.OTHER,
            "subcategory_other": "Rencontre d'anciennes élèves",
        }
    )

    assert not form.is_valid()
    assert "subcategory_other" in form.errors


def test_the_other_subcategory_demands_its_free_text():
    form = EventSubcategoryForm(
        data={"subcategory": Event.Subcategory.OTHER, "subcategory_other": ""}
    )

    assert not form.is_valid()
    assert "subcategory_other" in form.errors


def test_a_free_text_left_over_from_another_subcategory_is_ignored():
    form = EventSubcategoryForm(
        data={
            "subcategory": Event.Subcategory.SALON,
            "subcategory_other": "Rencontre d'anciennes",
        }
    )

    assert form.is_valid()
    assert form.resolved_subcategory == "salon"


def test_a_subcategory_is_required():
    assert not EventSubcategoryForm(data={}).is_valid()


@pytest.mark.django_db
def test_the_form_prefilled_from_an_event_reads_a_listed_subcategory_straight_off_the_event(event):
    answers = EventSubcategoryForm(event=event).initial

    assert answers == {
        "subcategory": event.subcategory,
        "subcategory_other": "",
        "audience": Event.Audience.EVERYONE,
        "target_roles": [],
    }
    assert EventSubcategoryForm(data=answers).is_valid()


@pytest.mark.django_db
def test_only_an_event_moderator_chooses_whom_the_event_is_for(pro, event_moderator_group):
    assert "audience" not in EventSubcategoryForm(user=pro).fields
    assert "target_roles" not in EventSubcategoryForm(user=pro).fields

    pro.groups.add(event_moderator_group)

    assert "audience" in EventSubcategoryForm(user=pro).fields
    assert "target_roles" in EventSubcategoryForm(user=pro).fields


@pytest.mark.django_db
def test_a_pro_choosing_whom_her_event_is_for_is_not_heard(pro):
    form = EventSubcategoryForm(
        data={**SALON, "audience": "targeted", "target_roles": ["pro"]}, user=pro
    )

    assert form.is_valid()
    assert form.event_fields == {"subcategory": "salon"}


@pytest.mark.django_db
def test_a_targeted_event_carries_the_roles_it_targets(moderator_pro):
    form = EventSubcategoryForm(
        data={
            **SALON,
            "audience": "targeted",
            "target_roles": ["beneficiary", "pending_training_ambassador"],
        },
        user=moderator_pro,
    )

    assert form.is_valid()
    assert form.event_fields == {
        "subcategory": "salon",
        "audience": "targeted",
        "target_roles": ["beneficiary", "pending_training_ambassador"],
    }


@pytest.mark.django_db
def test_a_targeted_event_demands_at_least_one_role(moderator_pro):
    form = EventSubcategoryForm(data={**SALON, "audience": "targeted"}, user=moderator_pro)

    assert not form.is_valid()
    assert "target_roles" in form.errors


@pytest.mark.django_db
def test_roles_left_ticked_on_an_event_for_everyone_are_ignored(moderator_pro):
    form = EventSubcategoryForm(
        data={**SALON, "audience": "everyone", "target_roles": ["pro"]}, user=moderator_pro
    )

    assert form.is_valid()
    assert form.event_fields["target_roles"] == []


@pytest.mark.django_db
def test_the_form_prefilled_from_an_event_puts_an_unlisted_subcategory_back_under_other(pro):
    """The mirror of `resolved_subcategory`: the free text returns to the field it came from."""

    event = build_event(pro, subcategory="Rencontre entre elles")
    event.save()

    form = EventSubcategoryForm(data=EventSubcategoryForm(event=event).initial)

    assert form.is_valid()
    assert form.resolved_subcategory == "Rencontre entre elles"


def test_event_fields_carries_the_resolved_subcategory():
    form = EventSubcategoryForm(
        data={"subcategory": Event.Subcategory.OTHER, "subcategory_other": "Rencontre"}
    )

    assert form.is_valid()
    assert form.event_fields == {"subcategory": "Rencontre"}


def test_the_select_lists_the_subcategories_alphabetically_with_other_last():
    labels = [str(label) for _, label in EventSubcategoryForm().fields["subcategory"].choices]

    assert labels[0] == "Sélectionner une option"
    assert labels[1:] == [str(label) for _, label in Event.Subcategory.sorted_choices()]
