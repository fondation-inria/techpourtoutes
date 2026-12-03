from datetime import time, timedelta

import pytest
from django.core import mail
from django.utils import timezone

from techpourtoutes.models import Event, SavedEvent, School
from techpourtoutes.services.event.import_school_open_houses import ImportSchoolOpenHouses

pytestmark = pytest.mark.django_db

URL = "https://www.ensimag.fr/portes-ouvertes"


def in_days(days):
    return timezone.localdate() + timedelta(days=days)


def slot(days, hours=" de 13h30 à 17h30", rest=""):
    return f"le {in_days(days):%d/%m/%Y}{hours}{rest}"


@pytest.fixture
def recommended_school(db):
    school = School(
        onisep_id="14008",
        name="École nationale supérieure d'informatique",
        address="681 rue de la Passerelle",
        postal_code="38402",
        city="Saint-Martin-d'Hères",
        cog_code="38421",
        longitude=5.76804,
        latitude=45.1935,
        recommended=True,
        open_house_label=slot(30),
    )
    school.save()
    return school


def label(school, value):
    School.objects.filter(pk=school.pk).update(open_house_label=value)


def test_a_recommended_school_open_house_becomes_an_approved_event(recommended_school):
    result = ImportSchoolOpenHouses()

    assert result.success
    event = Event.objects.get()
    assert event.school == recommended_school
    assert event.created_by.email == "plateforme@techpourtoutes.io"
    assert event.status == Event.Status.APPROVED
    assert event.subcategory == Event.Subcategory.OPEN_HOUSE
    assert event.title == "École nationale supérieure d'informatique - Portes ouvertes"
    assert event.organizer == recommended_school.name
    assert (event.start_date, event.end_date) == (in_days(30), in_days(30))
    assert (event.start_time, event.end_time) == (time(13, 30), time(17, 30))
    assert event.shows_times
    assert event.location_type == Event.LocationType.PHYSICAL
    assert event.location_label == "681 rue de la Passerelle 38402 Saint-Martin-d'Hères"
    assert (event.longitude, event.latitude) == (5.76804, 45.1935)
    assert event.price == 0
    assert event.access_type == Event.AccessType.OPEN
    assert event.description.startswith(
        "École nationale supérieure d'informatique t'ouvre ses portes"
    )
    assert event.description.endswith("disponibles sur le site de l'établissement.")


def test_the_open_houses_are_authored_by_the_configured_platform_address(
    recommended_school, settings
):
    settings.PLATFORM_PRO_EMAIL = "plateforme@example.com"

    ImportSchoolOpenHouses()

    assert Event.objects.get().created_by.email == "plateforme@example.com"


def test_an_open_house_without_hours_gets_hidden_generic_ones(recommended_school):
    label(recommended_school, slot(30, hours=""))

    ImportSchoolOpenHouses()

    event = Event.objects.get()
    assert (event.start_time, event.end_time) == (time(0, 0), time(23, 59))
    assert not event.shows_times


def test_the_link_after_voir_is_the_registration_link(recommended_school):
    label(recommended_school, slot(30, rest=f" (sur inscription) voir {URL}"))

    ImportSchoolOpenHouses()

    event = Event.objects.get()
    assert event.registration_url == URL
    assert event.access_type == Event.AccessType.REGISTRATION
    assert event.description.endswith(f"disponibles sur le site de l'établissement : {URL}")


def test_without_a_link_of_its_own_the_open_house_points_to_the_school_website(
    recommended_school,
):
    School.objects.update(website="https://www.ensimag.fr/")

    ImportSchoolOpenHouses()

    event = Event.objects.get()
    assert event.registration_url == "https://www.ensimag.fr/"
    assert event.description.endswith("site de l'établissement : https://www.ensimag.fr/")


def test_the_open_house_link_wins_over_the_school_website(recommended_school):
    School.objects.update(website="https://www.ensimag.fr/")
    label(recommended_school, slot(30, rest=f" voir {URL}"))

    ImportSchoolOpenHouses()

    assert Event.objects.get().registration_url == URL


def test_the_remark_of_the_school_is_added_to_the_description(recommended_school):
    label(recommended_school, slot(30, rest=" (sur rendez-vous)"))

    ImportSchoolOpenHouses()

    assert (
        "\n\nPrécisions de l'établissement : sur rendez-vous.\n\n"
        in Event.objects.get().description
    )


def test_a_school_left_out_of_the_recommendation_gets_no_event(recommended_school):
    School.objects.update(recommended=False)

    ImportSchoolOpenHouses()

    assert not Event.objects.exists()


def test_a_school_without_coordinates_gets_no_event(recommended_school):
    School.objects.update(latitude=None, longitude=None)

    ImportSchoolOpenHouses()

    assert not Event.objects.exists()


@pytest.mark.parametrize(
    "value",
    [
        slot(30, rest=", en virtuel"),
        f"du {in_days(30):%d/%m/%Y} au {in_days(37):%d/%m/%Y}",
        slot(-2),
    ],
    ids=["online", "longer than a week", "already over"],
)
def test_some_open_houses_are_left_out(recommended_school, value):
    label(recommended_school, value)

    ImportSchoolOpenHouses()

    assert not Event.objects.exists()


def test_importing_again_updates_the_event_in_place(recommended_school):
    ImportSchoolOpenHouses()
    slug = Event.objects.get().slug
    label(recommended_school, slot(30, hours=" de 10h00 à 12h00"))

    ImportSchoolOpenHouses()

    event = Event.objects.get()
    assert event.slug == slug
    assert (event.start_time, event.end_time) == (time(10), time(12))


def test_importing_again_moves_the_event_with_its_school(recommended_school):
    ImportSchoolOpenHouses()
    School.objects.update(address="1 rue de Rivoli", postal_code="75001", cog_code="75101")

    ImportSchoolOpenHouses()

    assert Event.objects.get().department_code == "75"


def test_importing_again_without_change_writes_nothing(recommended_school):
    label(recommended_school, slot(30, rest=f" (sur inscription) voir {URL}"))
    ImportSchoolOpenHouses()
    updated_at = Event.objects.get().updated_at

    ImportSchoolOpenHouses()

    assert Event.history.count() == 1
    assert Event.objects.get().updated_at == updated_at


def test_a_changed_open_house_is_announced_to_who_saved_it(
    recommended_school, beneficiary, django_capture_on_commit_callbacks
):
    ImportSchoolOpenHouses()
    SavedEvent.objects.create(event=Event.objects.get(), beneficiary=beneficiary)
    label(recommended_school, slot(30, hours=" de 10h00 à 12h00"))

    with django_capture_on_commit_callbacks(execute=True):
        ImportSchoolOpenHouses()

    assert [message.to for message in mail.outbox] == [[beneficiary.email]]
    assert "10h00" in mail.outbox[0].body


@pytest.mark.parametrize("status", [Event.Status.APPROVED, Event.Status.REJECTED])
def test_an_open_house_is_only_announced_when_it_changed_while_approved(
    recommended_school, beneficiary, status, django_capture_on_commit_callbacks
):
    ImportSchoolOpenHouses()
    Event.objects.update(status=status)
    SavedEvent.objects.create(event=Event.objects.get(), beneficiary=beneficiary)
    if status == Event.Status.REJECTED:
        label(recommended_school, slot(30, hours=" de 10h00 à 12h00"))

    with django_capture_on_commit_callbacks(execute=True):
        ImportSchoolOpenHouses()

    assert not mail.outbox


def test_a_rejected_open_house_stays_rejected_but_follows_onisep(recommended_school):
    ImportSchoolOpenHouses()
    Event.objects.update(status=Event.Status.REJECTED)
    label(recommended_school, slot(30, hours=" de 10h00 à 12h00"))

    ImportSchoolOpenHouses()

    event = Event.objects.get()
    assert event.status == Event.Status.REJECTED
    assert (event.start_time, event.end_time) == (time(10), time(12))


def test_a_rejected_open_house_stays_rejected_after_a_gap(recommended_school):
    ImportSchoolOpenHouses()
    Event.objects.update(status=Event.Status.REJECTED)
    School.objects.update(recommended=False)
    ImportSchoolOpenHouses()
    School.objects.update(recommended=True)

    ImportSchoolOpenHouses()

    assert Event.objects.get().status == Event.Status.REJECTED


def test_an_upcoming_open_house_gone_from_onisep_is_deleted(recommended_school):
    ImportSchoolOpenHouses()
    label(recommended_school, slot(45))

    ImportSchoolOpenHouses()

    assert list(Event.objects.values_list("start_date", flat=True)) == [in_days(45)]


@pytest.mark.parametrize("saved_days", [[31], [30, 31]], ids=["second day", "both days"])
def test_a_day_merged_into_a_range_hands_its_saves_over(
    recommended_school, beneficiary, saved_days
):
    label(recommended_school, f"{slot(30)} | {slot(31, hours=' de 10h00 à 12h00')}")
    ImportSchoolOpenHouses()
    for days in saved_days:
        SavedEvent.objects.create(
            event=Event.objects.get(start_date=in_days(days)), beneficiary=beneficiary
        )
    label(recommended_school, f"{slot(30)} | {slot(31)}")

    ImportSchoolOpenHouses()

    event = Event.objects.get()
    assert (event.start_date, event.end_date) == (in_days(30), in_days(31))
    assert list(event.saved_by.all()) == [beneficiary]


def test_a_past_open_house_is_kept(recommended_school):
    ImportSchoolOpenHouses()
    Event.objects.update(start_date=in_days(-3), end_date=in_days(-3))
    label(recommended_school, "")

    ImportSchoolOpenHouses()

    assert Event.objects.count() == 1


def test_an_event_of_a_pro_is_never_touched(recommended_school, event):
    label(recommended_school, "")

    ImportSchoolOpenHouses()

    assert Event.objects.get() == event
