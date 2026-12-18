import re
from datetime import timedelta
from urllib.parse import urlencode

import pytest
from django.core import mail
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse, reverse_lazy
from django.utils import timezone

from techpourtoutes.models import Event, EventRegistration, Pro, SavedEvent

from ..models.test_event import build_event

NEW_EVENT_URL = reverse_lazy("new_event")
CREATE_URL = reverse_lazy("create_event")
IMAGE_UPLOAD_URL = reverse_lazy("create_event_image_upload")
UPDATE_URL = reverse_lazy("update_event")
EDIT_ADDITIONAL_INFORMATION_URL = reverse_lazy("edit_pro_additional_information")
UPDATE_ADDITIONAL_INFORMATION_URL = reverse_lazy("update_pro_additional_information")

new_event_recipients = override_settings(
    COALITION_PUBLIC_INSTITUTION_RECIPIENTS=["agir@techpourtoutes.io"],
)

SUBCATEGORY = {"subcategory": Event.Subcategory.SALON, "audience": Event.Audience.EVERYONE}

START = timezone.localdate() + timedelta(days=30)

DETAILS = {
    "organizer": "Numeum",
    "title": "Salon des métiers du numérique",
    "description": "Une journée pour rencontrer des professionnelles.",
    "start_date": START.isoformat(),
    "start_time": "09:00",
    "end_date": (START + timedelta(days=1)).isoformat(),
    "end_time": "18:00",
}

LOCATION = {
    "location_type": Event.LocationType.PHYSICAL,
    "address": "8 Boulevard du Port",
    "postal_code": "80000",
    "city": "Amiens",
    "cog_code": "80021",
    "longitude": "2.29009",
    "latitude": "49.897443",
    "ban_id": "80021_6590_00008",
    "access_type": Event.AccessType.OPEN,
    "pricing": "free",
}


TARGETED = {"audience": Event.Audience.TARGETED, "target_roles": ["beneficiary", "pro"]}


# The client carries every answer collected so far in hidden inputs, so a step is always
# posted with the whole payload rather than by chaining requests.
def answers(**overrides):
    return SUBCATEGORY | DETAILS | LOCATION | overrides


@pytest.fixture
def pro(pro):
    """The funnel only opens once she has said what type of structure she works in."""
    pro.structure_type = Pro.StructureType.PUBLIC_INSTITUTION
    pro.save()
    return pro


@pytest.mark.django_db
def test_new_event_first_asks_a_pro_without_a_structure_type_to_complete_her_profile(client, pro):
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)

    response = client.get(NEW_EVENT_URL)

    assert response.status_code == 302
    assert response["Location"] == (
        f"{EDIT_ADDITIONAL_INFORMATION_URL}?{urlencode({'next': NEW_EVENT_URL})}"
    )


@pytest.mark.django_db
def test_edit_event_first_asks_a_pro_without_a_structure_type_to_complete_her_profile(
    client, pro, event
):
    """An event proposed before the type of structure was asked: the team told about her
    changes follows it all the same."""
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)
    edit_url = f"{reverse('edit_event', args=[event.pk])}?{urlencode({'back': '/x/'})}"

    response = client.get(edit_url)

    assert response.status_code == 302
    assert response["Location"] == (
        f"{EDIT_ADDITIONAL_INFORMATION_URL}?{urlencode({'next': edit_url})}"
    )


@pytest.mark.django_db
def test_edit_pro_additional_information_only_asks_what_her_profile_lacks(client, pro):
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)

    content = client.get(EDIT_ADDITIONAL_INFORMATION_URL).content.decode()

    assert 'name="structure_type"' in content
    assert 'name="job_title"' not in content
    assert f'hx-post="{UPDATE_ADDITIONAL_INFORMATION_URL}"' in content


@pytest.mark.django_db
def test_edit_pro_additional_information_posts_on_to_where_she_was_going(client, pro, event):
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)
    query = urlencode({"next": reverse("edit_event", args=[event.pk])})

    content = client.get(f"{EDIT_ADDITIONAL_INFORMATION_URL}?{query}").content.decode()

    assert f'hx-post="{UPDATE_ADDITIONAL_INFORMATION_URL}?{query}"' in content


@pytest.mark.django_db
@pytest.mark.parametrize("account", ["beneficiary", "training_ambassador"])
def test_edit_pro_additional_information_is_reserved_to_pros(client, request, account):
    client.force_login(request.getfixturevalue(account))

    response = client.get(EDIT_ADDITIONAL_INFORMATION_URL, follow=True)

    assert response.redirect_chain[-1][0] == reverse("show_account")


@pytest.mark.django_db
def test_update_pro_additional_information_saves_her_profile_and_opens_the_funnel(client, pro):
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)

    response = client.post(UPDATE_ADDITIONAL_INFORMATION_URL, {"structure_type": "association"})

    assert response["HX-Redirect"] == NEW_EVENT_URL
    pro.refresh_from_db()
    assert pro.structure_type == Pro.StructureType.ASSOCIATION


@pytest.mark.django_db
def test_update_pro_additional_information_goes_on_to_the_event_being_edited(client, pro, event):
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)
    edit_url = reverse("edit_event", args=[event.pk])

    response = client.post(
        f"{UPDATE_ADDITIONAL_INFORMATION_URL}?{urlencode({'next': edit_url})}",
        {"structure_type": "association"},
    )

    assert response["HX-Redirect"] == edit_url


@pytest.mark.django_db
def test_update_pro_additional_information_ignores_a_next_off_the_site(client, pro):
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)

    response = client.post(
        f"{UPDATE_ADDITIONAL_INFORMATION_URL}?{urlencode({'next': 'https://evil.example/'})}",
        {"structure_type": "association"},
    )

    assert response["HX-Redirect"] == NEW_EVENT_URL


@pytest.mark.django_db
def test_update_pro_additional_information_keeps_an_invalid_answer_on_screen(client, pro):
    pro.structure_type = ""
    pro.save()
    client.force_login(pro)

    response = client.post(UPDATE_ADDITIONAL_INFORMATION_URL, {"structure_type": ""})

    assert "HX-Redirect" not in response
    assert 'name="structure_type"' in response.content.decode()
    pro.refresh_from_db()
    assert pro.structure_type == ""


@pytest.mark.django_db
def test_update_pro_additional_information_rejects_a_get(client, pro):
    client.force_login(pro)

    assert client.get(UPDATE_ADDITIONAL_INFORMATION_URL).status_code == 405


@pytest.mark.django_db
@pytest.mark.parametrize("account", ["beneficiary", "training_ambassador"])
@pytest.mark.parametrize("url", [NEW_EVENT_URL, reverse("index_pro_events")])
def test_the_event_pages_are_reserved_to_pros(client, request, account, url):
    client.force_login(request.getfixturevalue(account))

    response = client.get(url, follow=True)

    assert response.redirect_chain[-1][0] == reverse("show_account")
    assert any("réservée aux professionnelles" in str(m) for m in response.context["messages"])


@pytest.mark.django_db
def test_an_anonymous_visitor_is_sent_to_the_login_page(client):
    response = client.get(NEW_EVENT_URL)

    assert response.status_code == 302
    assert reverse("login_request") in response["Location"]


@pytest.mark.django_db
def test_the_first_screen_asks_for_the_subcategory(client, pro):
    client.force_login(pro)

    content = client.get(NEW_EVENT_URL).content.decode()

    assert 'name="action" value="subcategory"' in content
    assert "voulez-vous proposer" in content


@pytest.mark.django_db
def test_the_first_screen_asks_an_event_moderator_only_whom_the_event_is_for(
    client, pro, event_moderator_group
):
    client.force_login(pro)

    assert 'name="audience"' not in client.get(NEW_EVENT_URL).content.decode()

    pro.groups.add(event_moderator_group)
    content = client.get(NEW_EVENT_URL).content.decode()

    assert 'name="audience"' in content
    assert re.search(r'name="target_roles"\s+value="approved_training_ambassador"', content)


@pytest.mark.django_db
def test_the_target_roles_travel_from_one_step_to_the_next(client, moderator_pro):
    client.force_login(moderator_pro)

    content = client.post(
        CREATE_URL, {"action": "subcategory", **SUBCATEGORY, **TARGETED}
    ).content.decode()

    assert 'type="hidden" name="target_roles" value="beneficiary"' in content
    assert 'type="hidden" name="target_roles" value="pro"' in content


@pytest.mark.django_db
def test_going_back_to_the_first_screen_keeps_every_target_role_ticked(client, moderator_pro):
    client.force_login(moderator_pro)

    content = client.post(
        CREATE_URL, {"action": "back", "to": "details", **SUBCATEGORY, **TARGETED}
    ).content.decode()

    assert re.search(r'name="target_roles"\s+value="beneficiary"\s+checked', content)
    assert re.search(r'name="target_roles"\s+value="pro"\s+checked', content)
    assert not re.search(r'value="approved_training_ambassador"\s+checked', content)


@pytest.mark.django_db
@new_event_recipients
def test_publishing_a_targeted_event_stores_the_roles_it_targets(client, moderator_pro):
    client.force_login(moderator_pro)

    client.post(CREATE_URL, {"action": "location", **answers(**TARGETED)})

    event = Event.objects.get()
    assert event.audience == Event.Audience.TARGETED
    assert event.target_roles == ["beneficiary", "pro"]


@pytest.mark.django_db
def test_the_location_screen_asks_no_registration_link_of_a_targeted_event(client, moderator_pro):
    client.force_login(moderator_pro)

    content = client.post(
        CREATE_URL, {"action": "details", **SUBCATEGORY, **TARGETED, **DETAILS}
    ).content.decode()

    assert 'name="access_type"' in content
    assert 'name="registration_url"' not in content


@pytest.mark.django_db
@new_event_recipients
def test_publishing_a_targeted_event_needs_no_registration_link(client, moderator_pro):
    client.force_login(moderator_pro)

    client.post(
        CREATE_URL,
        {"action": "location", **answers(**TARGETED, access_type=Event.AccessType.REGISTRATION)},
    )

    assert Event.objects.get().registration_url == ""


@pytest.mark.django_db
def test_a_pro_claiming_a_targeted_event_still_gives_its_registration_link(client, pro):
    client.force_login(pro)

    client.post(
        CREATE_URL,
        {"action": "location", **answers(**TARGETED, access_type=Event.AccessType.REGISTRATION)},
    )

    assert not Event.objects.exists()


@pytest.mark.django_db
def test_a_valid_category_leads_to_the_details_screen(client, pro):
    client.force_login(pro)

    content = client.post(CREATE_URL, {"action": "subcategory", **SUBCATEGORY}).content.decode()

    assert 'name="action" value="details"' in content
    assert "Nom de l&#x27;organisateur" in content


@pytest.mark.django_db
def test_the_details_screen_prefills_the_organizer_with_her_structure_name(client, pro):
    client.force_login(pro)

    content = client.post(CREATE_URL, {"action": "subcategory", **SUBCATEGORY}).content.decode()

    assert 'value="Inria"' in content


@pytest.mark.django_db
def test_the_details_screen_leaves_the_organizer_blank_for_an_event_moderator(
    client, moderator_pro
):
    client.force_login(moderator_pro)

    content = client.post(CREATE_URL, {"action": "subcategory", **SUBCATEGORY}).content.decode()

    assert 'value="Inria"' not in content


@pytest.mark.django_db
def test_the_details_screen_keeps_the_organizer_she_cleared(client, pro):
    """Once she has seen the screen, her answer travels with the others, even an empty one."""
    client.force_login(pro)

    content = client.post(
        CREATE_URL, {"action": "back", "to": "location", **SUBCATEGORY, **DETAILS, "organizer": ""}
    ).content.decode()

    assert 'value="Inria"' not in content


@pytest.mark.django_db
def test_a_missing_category_stays_on_the_first_screen(client, pro):
    client.force_login(pro)

    content = client.post(CREATE_URL, {"action": "subcategory"}).content.decode()

    assert 'name="action" value="subcategory"' in content


@pytest.mark.django_db
def test_a_valid_details_screen_leads_to_the_location_screen(client, pro):
    client.force_login(pro)

    content = client.post(
        CREATE_URL, {"action": "details", **SUBCATEGORY, **DETAILS}
    ).content.decode()

    assert 'name="action" value="location"' in content
    assert "Où se déroule" in content


@pytest.mark.django_db
def test_the_price_question_is_asked_by_the_shared_segmented_component(client, pro):
    """Gratuit/Payant is a field of its own, so it renders as radios like the two questions
    above it rather than as buttons wired to the price input."""
    client.force_login(pro)

    content = client.post(
        CREATE_URL, {"action": "details", **SUBCATEGORY, **DETAILS}
    ).content.decode()

    assert "est-il gratuit" in content
    assert 'name="pricing"' in content
    assert 'value="paid"' in content


@pytest.mark.django_db
def test_the_details_screen_carries_the_category_forward(client, pro):
    client.force_login(pro)

    content = client.post(CREATE_URL, {"action": "subcategory", **SUBCATEGORY}).content.decode()

    assert 'name="subcategory" value="salon"' in content


@pytest.mark.django_db
def test_going_back_re_renders_the_previous_screen_prefilled(client, pro):
    client.force_login(pro)

    content = client.post(
        CREATE_URL, {"action": "back", "to": "location", **SUBCATEGORY, **DETAILS}
    ).content.decode()

    assert 'name="action" value="details"' in content
    assert "Salon des métiers du numérique" in content
    # The step's own fields come back as visible inputs, never also as hidden carried ones.
    assert 'type="hidden" name="title"' not in content


@pytest.mark.django_db
def test_an_unknown_action_falls_back_to_the_first_screen(client, pro):
    """A forged `action` must not skip a step: it is treated as the first one."""
    client.force_login(pro)

    content = client.post(CREATE_URL, {"action": "n-importe-quoi", **answers()}).content.decode()

    assert 'name="action" value="details"' in content


@pytest.mark.django_db
def test_going_back_from_an_unknown_step_lands_on_the_first_screen(client, pro):
    client.force_login(pro)

    content = client.post(
        CREATE_URL, {"action": "back", "to": "n-importe-quoi", **SUBCATEGORY}
    ).content.decode()

    assert 'name="action" value="subcategory"' in content


@pytest.mark.django_db
@new_event_recipients
def test_publishing_creates_a_pending_event_and_sends_both_mails(client, pro):
    client.force_login(pro)

    content = client.post(CREATE_URL, {"action": "location", **answers()}).content.decode()

    event = Event.objects.get()
    assert event.created_by == pro
    assert event.status == Event.Status.PENDING
    assert event.title == "Salon des métiers du numérique"
    assert "en cours de validation" in content
    assert {tuple(msg.to) for msg in mail.outbox} == {
        (pro.email,),
        ("agir@techpourtoutes.io",),
    }


@pytest.mark.django_db
@new_event_recipients
def test_publishing_stores_the_uploaded_image_and_its_alternative_text(
    client, pro, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    key = storages["public"].save("events/0123456789abcdef0123456789abcdef.png", ContentFile(b"p"))
    client.force_login(pro)

    client.post(
        CREATE_URL,
        {
            "action": "location",
            **answers(image=key, image_alt="Une porte ouverte", image_credit="Jane Doe"),
        },
    )

    event = Event.objects.get()
    assert event.image.name == key
    assert event.image_alt == "Une porte ouverte"
    assert event.image_credit == "Jane Doe"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "subcategory, color",
    [
        (SUBCATEGORY, "green"),
        ({"subcategory": "other", "subcategory_other": "Rencontre d'anciennes"}, "purple"),
    ],
)
def test_the_image_preview_takes_the_color_of_the_category_chosen_earlier(
    client, pro, subcategory, color
):
    client.force_login(pro)

    content = client.post(CREATE_URL, {"action": "subcategory", **subcategory}).content.decode()

    assert f'data-image-preview class="bg-{color}-500' in content


@pytest.mark.django_db
@new_event_recipients
def test_create_event_links_to_the_published_event_with_a_way_back_to_the_pro_events(
    client, moderator_pro
):
    client.force_login(moderator_pro)

    content = client.post(CREATE_URL, {"action": "location", **answers()}).content.decode()

    back = urlencode({"back": reverse("index_pro_events")})
    show_url = f"{reverse('show_event', args=[Event.objects.get().slug])}?{back}"
    assert f'href="{show_url}"' in content


@pytest.mark.django_db
@new_event_recipients
def test_a_moderator_is_told_her_event_is_already_online(client, moderator_pro):
    client.force_login(moderator_pro)

    content = client.post(CREATE_URL, {"action": "location", **answers()}).content.decode()

    assert Event.objects.get().status == Event.Status.APPROVED
    assert "Votre événement est en ligne" in content
    assert "en cours de validation" not in content


@pytest.mark.django_db
@new_event_recipients
def test_publishing_re_validates_every_earlier_step(client, pro):
    """A forged payload must not slip past: the last screen replays all three validators."""
    client.force_login(pro)

    content = client.post(
        CREATE_URL, {"action": "location", **answers(end_date="2026-09-01")}
    ).content.decode()

    assert not Event.objects.exists()
    assert not mail.outbox
    assert 'name="action" value="details"' in content


@pytest.mark.django_db
@new_event_recipients
def test_publishing_an_online_event_stores_no_address(client, pro):
    client.force_login(pro)

    client.post(
        CREATE_URL,
        {
            "action": "location",
            **answers(
                location_type=Event.LocationType.ONLINE, online_url="https://example.org/live"
            ),
        },
    )

    event = Event.objects.get()
    assert event.online_url == "https://example.org/live"
    assert event.address == ""
    assert event.latitude is None


# ------------------- the pro's own listing -------------------

MY_EVENTS_URL = reverse_lazy("index_pro_events")


def approved_event(pro, **overrides):
    return build_event(pro, **{"status": Event.Status.APPROVED, **overrides})


@pytest.mark.django_db
def test_index_pro_events_is_reserved_to_pros(client, beneficiary):
    client.force_login(beneficiary)

    response = client.get(MY_EVENTS_URL, follow=True)

    assert response.redirect_chain[-1][0] == reverse("show_account")


@pytest.mark.django_db
def test_index_pro_events_lists_the_upcoming_events_from_the_nearest_to_the_furthest(client, pro):
    today = timezone.localdate()
    for title, days in [("Dans deux mois", 60), ("Dans cinq jours", 5)]:
        day = today + timedelta(days=days)
        approved_event(pro, title=title, start_date=day, end_date=day).save()
    client.force_login(pro)

    content = client.get(MY_EVENTS_URL).content.decode()

    assert content.index("Dans cinq jours") < content.index("Dans deux mois")


@pytest.mark.django_db
def test_index_pro_events_cards_link_to_the_event_page(client, pro):
    salon = approved_event(pro, title="Salon des métiers du numérique")
    salon.save()
    client.force_login(pro)

    content = client.get(MY_EVENTS_URL).content.decode()

    assert reverse("show_event", args=[salon.slug]) in content


@pytest.mark.django_db
def test_index_pro_events_ignores_the_events_of_another_pro(client, pro, valid_pro_model_data):
    other = Pro(**{**valid_pro_model_data, "username": "bea@example.com"})
    other.save()
    approved_event(other, title="Forum d'une autre").save()
    client.force_login(pro)

    assert "une autre" not in client.get(MY_EVENTS_URL).content.decode()


@pytest.mark.django_db
def test_index_pro_events_lists_the_events_awaiting_validation(client, pro, event):
    """The `event` fixture is PENDING: its card sits under its own heading, and opens like
    any other — only its author can follow the link."""
    client.force_login(pro)

    content = client.get(MY_EVENTS_URL).content.decode()

    assert "Événements en attente de validation" in content
    assert event.title in content
    assert reverse("show_event", args=[event.slug]) in content


@pytest.mark.django_db
def test_index_pro_events_hides_the_pending_section_when_nothing_waits(client, pro):
    approved_event(pro).save()
    client.force_login(pro)

    assert "en attente de validation" not in client.get(MY_EVENTS_URL).content.decode()


@pytest.mark.django_db
def test_index_pro_events_lists_the_past_events_under_their_own_heading(client, pro):
    today = timezone.localdate()
    approved_event(
        pro,
        title="Hackathon de l'an dernier",
        start_date=today - timedelta(days=3),
        end_date=today - timedelta(days=1),
    ).save()
    client.force_login(pro)

    content = client.get(MY_EVENTS_URL).content.decode()

    assert "Événements passés" in content
    assert "an dernier" in content


@pytest.mark.django_db
def test_index_pro_events_hides_the_past_section_when_there_is_none(client, pro):
    approved_event(pro).save()
    client.force_login(pro)

    assert "Événements passés" not in client.get(MY_EVENTS_URL).content.decode()


@pytest.mark.django_db
def test_index_pro_events_illustrates_the_empty_state(client, pro):
    client.force_login(pro)

    content = client.get(MY_EVENTS_URL).content.decode()

    assert "Vous n'avez aucun événement validé en cours ou à venir." in content
    assert "empty-event-bg" in content


# ------------------- the beneficiary's own listing -------------------

BENEFICIARY_EVENTS_URL = reverse_lazy("index_beneficiary_events")


def targeted_event(pro, **overrides):
    return approved_event(
        pro,
        audience=Event.Audience.TARGETED,
        target_roles=[Event.TargetRole.BENEFICIARY],
        access_type=Event.AccessType.REGISTRATION,
        **overrides,
    )


def saved(event, beneficiary):
    event.save()
    SavedEvent(event=event, beneficiary=beneficiary).save()
    return event


def registered(event, beneficiary):
    event.save()
    EventRegistration(event=event, user=beneficiary).save()
    return event


@pytest.mark.django_db
def test_index_beneficiary_events_lists_her_saved_and_registered_events_once_each(
    client, pro, beneficiary
):
    saved(approved_event(pro, title="Salon enregistré"), beneficiary)
    registered(targeted_event(pro, title="Atelier suivi"), beneficiary)
    both = registered(targeted_event(pro, title="Hackathon doublé"), beneficiary)
    SavedEvent(event=both, beneficiary=beneficiary).save()
    approved_event(pro, title="Forum ignoré").save()
    client.force_login(beneficiary)

    content = client.get(BENEFICIARY_EVENTS_URL).content.decode()

    assert "Salon enregistré" in content
    assert "Atelier suivi" in content
    assert content.count("Hackathon doublé</h2>") == 1
    assert "Forum ignoré" not in content
    assert "3&nbsp;événements" in content


@pytest.mark.django_db
def test_index_beneficiary_events_lists_from_the_nearest_to_the_furthest(client, pro, beneficiary):
    today = timezone.localdate()
    far, near = today + timedelta(days=60), today + timedelta(days=5)
    registered(
        targeted_event(pro, title="Dans deux mois", start_date=far, end_date=far), beneficiary
    )
    saved(
        approved_event(pro, title="Dans cinq jours", start_date=near, end_date=near), beneficiary
    )
    client.force_login(beneficiary)

    content = client.get(BENEFICIARY_EVENTS_URL).content.decode()

    assert content.index("Dans cinq jours") < content.index("Dans deux mois")


@pytest.mark.django_db
def test_index_beneficiary_events_leaves_out_the_past_events(client, pro, beneficiary):
    today = timezone.localdate()
    saved(
        approved_event(
            pro,
            title="Hackathon de l'an dernier",
            start_date=today - timedelta(days=3),
            end_date=today - timedelta(days=1),
        ),
        beneficiary,
    )
    client.force_login(beneficiary)

    assert "an dernier" not in client.get(BENEFICIARY_EVENTS_URL).content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("status", "listed", "left_out"),
    [
        ("registered", "Atelier suivi", "Salon enregistré"),
        ("saved", "Salon enregistré", "Atelier suivi"),
    ],
)
def test_index_beneficiary_events_keeps_the_events_of_the_ticked_status(
    client, pro, beneficiary, status, listed, left_out
):
    saved(approved_event(pro, title="Salon enregistré"), beneficiary)
    registered(targeted_event(pro, title="Atelier suivi"), beneficiary)
    client.force_login(beneficiary)

    content = client.get(BENEFICIARY_EVENTS_URL, {"status": status}).content.decode()

    assert listed in content
    assert left_out not in content


@pytest.mark.django_db
def test_index_beneficiary_events_tells_the_registered_event_from_the_saved_one(
    client, pro, beneficiary
):
    atelier = registered(targeted_event(pro, title="Atelier suivi"), beneficiary)
    salon = saved(targeted_event(pro, title="Salon enregistré"), beneficiary)
    client.force_login(beneficiary)

    content = client.get(BENEFICIARY_EVENTS_URL).content.decode()

    assert reverse("destroy_event_registration", args=[atelier.pk]) in content
    assert reverse("create_event_registration", args=[salon.pk]) in content
    assert reverse("update_saved_event", args=[atelier.pk]) in content
    assert reverse("update_saved_event", args=[salon.pk]) in content
    assert "bookmark_rosette" in content
    assert reverse("show_event", args=[salon.slug]) in content


@pytest.mark.django_db
def test_index_beneficiary_events_costs_the_same_queries_whatever_the_number_of_events(
    client, pro, beneficiary
):
    def queries():
        with CaptureQueriesContext(connection) as captured:
            client.get(BENEFICIARY_EVENTS_URL)
        return len(captured)

    saved(approved_event(pro, title="Premier"), beneficiary)
    client.force_login(beneficiary)
    one = queries()
    registered(targeted_event(pro, title="Deuxième"), beneficiary)
    saved(targeted_event(pro, title="Troisième"), beneficiary)

    assert queries() == one


@pytest.mark.django_db
def test_index_beneficiary_events_illustrates_the_empty_state(client, beneficiary):
    client.force_login(beneficiary)

    content = client.get(BENEFICIARY_EVENTS_URL).content.decode()

    assert "Tu n'as aucun événement à venir." in content
    assert "empty-event-bg" in content


# ------------------- editing an event -------------------


def edit_url(event):
    return reverse("edit_event", args=[event.pk])


@pytest.mark.django_db
def test_edit_event_opens_the_funnel_on_the_answers_the_event_already_holds(client, pro, event):
    client.force_login(pro)

    content = client.get(edit_url(event)).content.decode()

    assert f'name="event" value="{event.pk}"' in content
    assert f'name="title" value="{event.title}"' in content
    assert f'value="{event.subcategory}" selected' in content or event.subcategory in content


@pytest.mark.django_db
def test_edit_event_ticks_every_role_the_event_targets(client, moderator_pro, event):
    event.audience = Event.Audience.TARGETED
    event.target_roles = ["beneficiary", "pro"]
    event.save()
    client.force_login(moderator_pro)

    content = client.get(edit_url(event)).content.decode()

    assert re.search(r'name="target_roles"\s+value="beneficiary"\s+checked', content)
    assert re.search(r'name="target_roles"\s+value="pro"\s+checked', content)


@pytest.mark.django_db
def test_edit_event_carries_the_dates_in_a_format_the_form_parses(client, pro, event):
    client.force_login(pro)

    content = client.get(edit_url(event)).content.decode()

    assert f'name="start_date" value="{event.start_date.isoformat()}"' in content
    assert f'name="start_time" value="{event.start_time.strftime("%H:%M")}"' in content


@pytest.mark.django_db
def test_edit_event_is_reserved_to_the_pro_who_submitted_it(client, event, valid_pro_model_data):
    other = Pro(**{**valid_pro_model_data, "username": "bea@example.com"})
    other.save()
    client.force_login(other)

    assert client.get(edit_url(event)).status_code == 404


@pytest.mark.django_db
@new_event_recipients
def test_editing_an_event_awaiting_validation_saves_it_without_asking(client, pro, event):
    client.force_login(pro)

    response = client.post(
        UPDATE_URL, {"action": "location", "event": str(event.pk), **answers(title="Nouveau nom")}
    )

    event.refresh_from_db()
    assert event.title == "Nouveau nom"
    assert response["HX-Redirect"].startswith(reverse("show_event", args=[event.slug]))
    assert [msg.to for msg in mail.outbox] == [["agir@techpourtoutes.io"]]


@pytest.mark.django_db
@new_event_recipients
def test_editing_an_approved_event_asks_before_publishing(client, pro, event):
    event.status = Event.Status.APPROVED
    event.save()
    client.force_login(pro)

    content = client.post(
        UPDATE_URL, {"action": "location", "event": str(event.pk), **answers(title="Nouveau nom")}
    ).content.decode()

    assert "Voulez-vous modifier votre événement" in content
    assert "Publier les modifications" in content
    assert "Quitter" in content
    event.refresh_from_db()
    assert event.title != "Nouveau nom"
    assert not mail.outbox


@pytest.mark.django_db
@new_event_recipients
def test_confirming_the_edit_of_an_approved_event_publishes_it(client, pro, event, beneficiary):
    event.status = Event.Status.APPROVED
    event.save()
    SavedEvent.objects.create(event=event, beneficiary=beneficiary)
    client.force_login(pro)

    response = client.post(
        UPDATE_URL,
        {
            "action": "location",
            "event": str(event.pk),
            "confirmed": "1",
            **answers(title="Nouveau nom"),
        },
    )

    event.refresh_from_db()
    assert event.title == "Nouveau nom"
    assert response["HX-Redirect"].startswith(reverse("show_event", args=[event.slug]))
    assert {tuple(msg.to) for msg in mail.outbox} == {
        ("agir@techpourtoutes.io",),
        (pro.email,),
        (beneficiary.email,),
    }


@pytest.mark.django_db
@new_event_recipients
def test_editing_an_event_that_belongs_to_another_pro_is_a_404(
    client, pro, event, valid_pro_model_data
):
    other = Pro(**{**valid_pro_model_data, "username": "bea@example.com"})
    other.save()
    client.force_login(other)

    response = client.post(
        UPDATE_URL, {"action": "location", "event": str(event.pk), **answers(title="Nouveau nom")}
    )

    assert response.status_code == 404
    event.refresh_from_db()
    assert event.title != "Nouveau nom"


@pytest.mark.django_db
@new_event_recipients
def test_a_forged_event_id_creates_nothing(client, pro):
    client.force_login(pro)

    response = client.post(UPDATE_URL, {"action": "location", "event": "pas-un-uuid", **answers()})

    assert response.status_code == 404
    assert not Event.objects.exists()


@pytest.mark.django_db
def test_the_event_being_edited_travels_from_one_step_to_the_next(client, pro, event):
    client.force_login(pro)

    content = client.post(
        UPDATE_URL, {"action": "subcategory", "event": str(event.pk), **SUBCATEGORY}
    ).content.decode()

    assert f'name="event" value="{event.pk}"' in content


@pytest.mark.django_db
def test_edit_event_carries_the_back_url_into_the_funnel(client, pro, event):
    client.force_login(pro)

    content = client.get(f"{edit_url(event)}?back=/mes-evenements/").content.decode()

    assert 'name="back" value="/mes-evenements/"' in content


@pytest.mark.django_db
def test_edit_event_ignores_an_unsafe_back_url(client, pro, event):
    client.force_login(pro)

    content = client.get(
        f"{edit_url(event)}?back=https://evil.example.com/mes-evenements/"
    ).content.decode()

    assert 'name="back"' not in content


@pytest.mark.django_db
@new_event_recipients
def test_updating_an_event_redirects_with_the_carried_back_url(client, pro, event):
    client.force_login(pro)

    response = client.post(
        UPDATE_URL,
        {
            "action": "location",
            "event": str(event.pk),
            "back": "/mes-evenements/",
            **answers(title="Nouveau nom"),
        },
    )

    show_url = reverse("show_event", args=[event.slug])
    assert response["HX-Redirect"] == f"{show_url}?back=%2Fmes-evenements%2F"


@pytest.mark.django_db
@new_event_recipients
def test_updating_an_event_without_a_back_url_redirects_to_the_pro_events(client, pro, event):
    client.force_login(pro)

    response = client.post(
        UPDATE_URL,
        {"action": "location", "event": str(event.pk), **answers(title="Nouveau nom")},
    )

    show_url = reverse("show_event", args=[event.slug])
    back = urlencode({"back": reverse("index_pro_events")})
    assert response["HX-Redirect"] == f"{show_url}?{back}"


@pytest.mark.django_db
def test_edit_event_quits_to_the_event_keeping_the_back_url(client, pro, event):
    client.force_login(pro)

    content = client.get(f"{edit_url(event)}?back=/evenements/").content.decode()

    show_url = reverse("show_event", args=[event.slug])
    assert f'href="{show_url}?{urlencode({"back": "/evenements/"})}"' in content


@pytest.mark.django_db
def test_edit_event_quits_to_the_event_with_a_way_back_to_the_pro_events(client, pro, event):
    client.force_login(pro)

    content = client.get(edit_url(event)).content.decode()

    show_url = reverse("show_event", args=[event.slug])
    assert f'href="{show_url}?{urlencode({"back": reverse("index_pro_events")})}"' in content


@pytest.mark.django_db
def test_new_event_still_quits_to_the_account(client, pro):
    client.force_login(pro)

    content = client.get(NEW_EVENT_URL).content.decode()

    assert f'href="{reverse("show_account")}"' in content


@pytest.mark.django_db
def test_edit_event_says_it_is_an_edit_rather_than_a_new_proposal(client, pro, event):
    client.force_login(pro)

    content = client.get(edit_url(event)).content.decode()

    assert "Modifier un événement" in content
    assert "Proposer un événement" not in content
    assert "quitter la modification" in content
    assert "création" not in content


@pytest.mark.django_db
def test_the_funnel_still_says_it_proposes_an_event_when_nothing_is_being_edited(client, pro):
    client.force_login(pro)

    content = client.get(NEW_EVENT_URL).content.decode()

    assert "Proposer un événement" in content
    assert "Modifier un événement" not in content


@pytest.mark.django_db
def test_a_later_step_of_an_edit_keeps_saying_it_is_an_edit(client, pro, event):
    client.force_login(pro)

    content = client.post(
        UPDATE_URL, {"action": "subcategory", "event": str(event.pk), **SUBCATEGORY}
    ).content.decode()

    assert "Modifier un événement" in content


@pytest.mark.django_db
def test_create_event_rejects_a_get(client, pro):
    """The funnel's screens are posted: the first one has a route of its own."""
    client.force_login(pro)

    assert client.get(CREATE_URL).status_code == 405


@pytest.mark.django_db
def test_update_event_rejects_a_get(client, pro):
    client.force_login(pro)

    assert client.get(UPDATE_URL).status_code == 405


@pytest.mark.django_db
def test_update_event_without_an_event_to_edit_is_a_404(client, pro):
    client.force_login(pro)

    assert client.post(UPDATE_URL, {"action": "location", **answers()}).status_code == 404


@pytest.mark.django_db
def test_the_funnel_page_renders_one_messages_block(client, pro):
    """The layout holds the only visible one: a step carries its own copy for htmx to swap
    in, and rendering both left two blocks — and two elements sharing an id."""
    client.force_login(pro)

    content = client.get(NEW_EVENT_URL).content.decode()

    assert content.count('id="messages"') == 1


@pytest.mark.django_db
def test_a_step_answering_alone_carries_the_messages_out_of_band(client, pro):
    """It replaces the block the layout holds instead of adding one of its own."""
    client.force_login(pro)

    response = client.post(CREATE_URL, SUBCATEGORY)

    content = response.content.decode()
    assert content.count('id="messages"') == 1
    assert 'hx-swap-oob="true"' in content


@pytest.mark.django_db
def test_create_event_image_upload_signs_an_upload_to_the_public_storage(client, pro):
    client.force_login(pro)

    response = client.post(
        IMAGE_UPLOAD_URL, {"content_type": "image/png", "content_length": 1_000}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["url"].startswith(reverse("create_local_upload", args=["public"]))
    assert body["key"].startswith("events/")
    assert body["headers"]["Content-Type"] == "image/png"


@pytest.mark.django_db
def test_create_event_image_upload_lets_through_a_compressed_image_only(client, pro):
    """The browser shrinks the image before its upload: what reaches the bucket is light."""
    client.force_login(pro)

    light = client.post(
        IMAGE_UPLOAD_URL, {"content_type": "image/webp", "content_length": 2 * 1024 * 1024}
    )
    heavy = client.post(
        IMAGE_UPLOAD_URL, {"content_type": "image/webp", "content_length": 2 * 1024 * 1024 + 1}
    )

    assert light.status_code == 200
    assert heavy.status_code == 400
    assert "trop lourd" in heavy.json()["error"]


@pytest.mark.django_db
def test_create_event_image_upload_refuses_a_file_that_is_not_an_image(client, pro):
    client.force_login(pro)

    response = client.post(
        IMAGE_UPLOAD_URL, {"content_type": "application/pdf", "content_length": 1_000}
    )

    assert response.status_code == 400
    assert "format" in response.json()["error"]


@pytest.mark.django_db
def test_create_event_image_upload_is_reserved_to_pros(client, beneficiary):
    client.force_login(beneficiary)

    response = client.post(IMAGE_UPLOAD_URL, {"content_type": "image/png"})

    assert response.status_code != 200


@pytest.mark.django_db
def test_create_event_image_upload_rejects_a_get(client, pro):
    client.force_login(pro)

    assert client.get(IMAGE_UPLOAD_URL).status_code == 405
