import threading
from datetime import date, time, timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.staticfiles import finders
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models.signals import pre_save
from django.utils import timezone

from techpourtoutes.models import Event, Pro, User
from techpourtoutes.tests.services.event.test_create_event import valid_forms
from techpourtoutes.utils.time_zones import TimeZone


def build_event(pro, **overrides):
    start = timezone.localdate() + timedelta(days=30)
    fields = {
        "title": "Portes ouvertes",
        "organizer": "École 42",
        "subcategory": Event.Subcategory.OPEN_HOUSE,
        "start_date": start,
        "end_date": start,
        "start_time": time(9, 0),
        "end_time": time(18, 0),
        "location_type": Event.LocationType.ONLINE,
        "access_type": Event.AccessType.OPEN,
        "price": Decimal("0"),
    }
    return Event(created_by=pro, **{**fields, **overrides})


@pytest.mark.django_db
def test_event_waits_for_validation_when_created(pro):
    event = build_event(pro)
    event.save()

    assert event.status == Event.Status.PENDING
    assert list(pro.events.all()) == [event]
    assert event.organizer == "École 42"
    assert str(event) == "Portes ouvertes"


@pytest.mark.django_db
def test_event_subcategory_label_falls_back_to_the_free_text(pro):
    listed = build_event(pro, subcategory=Event.Subcategory.HACKATHON)
    free = build_event(pro, subcategory="Rencontre d'anciennes")

    assert listed.subcategory_label == "Hackathon"
    assert free.subcategory_label == "Rencontre d'anciennes"


def test_every_subcategory_belongs_to_exactly_one_category():
    listed = [sub for subs in Event.SUBCATEGORIES.values() for sub in subs]

    assert sorted(listed) == sorted(Event.Subcategory.values)


@pytest.mark.django_db
def test_event_category_is_derived_from_its_subcategory(pro):
    event = build_event(pro, subcategory=Event.Subcategory.JOB_DATING)

    assert event.category == Event.Category.EMPLOYMENT
    assert event.category_label == "Emploi"


@pytest.mark.django_db
def test_a_free_text_subcategory_lands_in_the_category_holding_other(pro):
    event = build_event(pro, subcategory="Rencontre d'anciennes")

    assert event.category == Event.Category.SOCIAL


@pytest.mark.django_db
def test_in_subcategory_brings_the_free_text_back_under_other(pro):
    free = build_event(pro, subcategory="Rencontre d'anciennes")
    free.save()
    other = build_event(pro, subcategory=Event.Subcategory.OTHER)
    other.save()
    build_event(pro, subcategory=Event.Subcategory.CEREMONY).save()

    assert set(Event.objects.in_subcategory(Event.Subcategory.OTHER)) == {free, other}


@pytest.mark.django_db
def test_in_category_returns_the_events_of_all_its_subcategories(pro):
    conference = build_event(pro, subcategory=Event.Subcategory.CONFERENCE)
    conference.save()
    round_table = build_event(pro, subcategory=Event.Subcategory.ROUND_TABLE)
    round_table.save()
    build_event(pro, subcategory=Event.Subcategory.HACKATHON).save()

    assert set(Event.objects.in_category(Event.Category.INFORMATION)) == {conference, round_table}


@pytest.mark.django_db
def test_in_category_includes_the_free_text_where_other_sits(pro):
    free = build_event(pro, subcategory="Rencontre d'anciennes")
    free.save()
    afterwork = build_event(pro, subcategory=Event.Subcategory.AFTERWORK)
    afterwork.save()
    build_event(pro, subcategory=Event.Subcategory.VISIT).save()

    assert set(Event.objects.in_category(Event.Category.SOCIAL)) == {free, afterwork}


@pytest.mark.django_db
def test_event_category_color_follows_its_category(pro):
    colors = {
        Event.Subcategory.CONFERENCE: "orange",
        Event.Subcategory.JOB_DATING: "yellow",
        Event.Subcategory.OPEN_HOUSE: "green",
        Event.Subcategory.AFTERWORK: "purple",
        Event.Subcategory.HACKATHON: "purple",
    }

    for subcategory, color in colors.items():
        assert build_event(pro, subcategory=subcategory).category_color == color


@pytest.mark.django_db
def test_a_free_text_subcategory_takes_the_color_of_the_category_holding_other(pro):
    event = build_event(pro, subcategory="Rencontre d'anciennes")

    assert event.category_color == "purple"


@pytest.mark.django_db
def test_image_url_falls_back_to_the_default_image_of_the_subcategory(pro):
    event = build_event(pro)

    assert event.image_url == "/static/images/events/guidance/open_house.webp"


@pytest.mark.django_db
def test_image_url_of_a_free_text_subcategory_falls_back_to_the_one_of_other(pro):
    event = build_event(pro, subcategory="Rencontre d'anciennes")

    assert event.image_url == "/static/images/events/social/other.webp"


def test_every_subcategory_has_a_default_image():

    for category, subcategories in Event.SUBCATEGORIES.items():
        for subcategory in subcategories:
            assert finders.find(f"images/events/{category}/{subcategory}.webp"), subcategory


@pytest.mark.django_db
def test_image_url_serves_the_uploaded_image_from_the_public_bucket(pro, s3_storages):
    event = build_event(pro, image="events/abc.png")

    assert event.image_url == "https://tpt-test-public.s3.amazonaws.com/events/abc.png"


@pytest.mark.django_db
def test_date_range_label_names_a_single_day_once(pro):
    event = build_event(pro, start_date=date(2026, 6, 12), end_date=date(2026, 6, 12))

    assert event.date_range_label == "le 12 juin 2026"


@pytest.mark.django_db
def test_date_range_label_writes_a_shared_month_once(pro):
    event = build_event(pro, start_date=date(2026, 6, 12), end_date=date(2026, 6, 14))

    assert event.date_range_label == "du 12 au 14 juin 2026"


@pytest.mark.django_db
def test_date_range_label_repeats_the_month_when_it_changes(pro):
    event = build_event(pro, start_date=date(2026, 6, 30), end_date=date(2026, 7, 2))

    assert event.date_range_label == "du 30 juin au 2 juillet 2026"


@pytest.mark.django_db
def test_date_range_label_repeats_the_year_when_it_changes(pro):
    event = build_event(pro, start_date=date(2026, 12, 30), end_date=date(2027, 1, 2))

    assert event.date_range_label == "du 30 décembre 2026 au 2 janvier 2027"


@pytest.mark.django_db
def test_price_label_says_free_rather_than_zero(pro):
    assert build_event(pro, price=Decimal("0")).price_label == "gratuit"


@pytest.mark.django_db
def test_price_label_shows_the_amount_and_hides_empty_cents(pro):
    assert build_event(pro, price=Decimal("20.50")).price_label == "20,50 €"
    assert build_event(pro, price=Decimal("20.00")).price_label == "20 €"


@pytest.mark.django_db
def test_event_rejects_an_end_date_before_its_start_date(pro):
    start = timezone.localdate() + timedelta(days=30)

    with pytest.raises(ValidationError):
        build_event(pro, start_date=start, end_date=start - timedelta(days=1)).save()


@pytest.mark.django_db
def test_event_rejects_an_end_time_before_its_start_time_on_a_single_day(pro):
    with pytest.raises(ValidationError):
        build_event(pro, start_time=time(18, 0), end_time=time(9, 0)).save()


@pytest.mark.django_db
def test_event_keeps_an_address_the_geocoding_api_never_resolved(pro):
    """The API only feeds the autocomplete: what the user typed is enough to save."""

    event = build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        address="Salle des fêtes, derrière la mairie",
    )
    event.save()

    assert event.address == "Salle des fêtes, derrière la mairie"
    assert event.latitude is None
    assert event.longitude is None
    assert event.ban_id == ""


@pytest.mark.django_db
def test_event_keeps_a_venue_with_no_street_address(pro):
    """A POI carries a name and a commune, never a street: the address columns stay empty."""

    event = build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        poi_name="Station F",
        city="Paris 13e Arrondissement",
        cog_code="75113",
        longitude=2.371699,
        latitude=48.833436,
    )
    event.save()

    assert event.address == ""
    assert event.postal_code == ""


@pytest.mark.django_db
def test_location_label_prefers_the_venue_over_the_address(pro):
    venue = build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        poi_name="Station F",
        city="Paris 13e Arrondissement",
    )
    address = build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        address="8 Boulevard du Port",
        postal_code="80000",
        city="Amiens",
    )

    assert venue.location_label == "Station F Paris 13e Arrondissement"
    assert address.location_label == "8 Boulevard du Port 80000 Amiens"


@pytest.mark.django_db
def test_past_and_upcoming_split_events_on_their_end_date(pro):
    """Read at midday, so the split falls on the date alone: an event ending today at 18:00
    is still to come. Where the two fall on the same day, the end time decides — that is the
    next test's business, and the clock the suite runs on must not decide it here, hence the
    fixed hours: an end time read off the real clock would fall before midday all morning."""

    today = timezone.localdate()
    midday = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
    over = build_event(
        pro, start_date=today - timedelta(days=3), end_date=today - timedelta(days=1)
    )
    over.save()
    ongoing = build_event(pro, start_date=today - timedelta(days=1), end_date=today)
    ongoing.save()
    later = build_event(
        pro, start_date=today + timedelta(days=1), end_date=today + timedelta(days=1)
    )
    later.save()

    with patch("django.utils.timezone.now", return_value=midday):
        assert list(Event.objects.past()) == [over]
        assert list(Event.objects.upcoming()) == [ongoing, later]


@pytest.mark.django_db
def test_past_and_upcoming_split_same_day_events_on_their_end_time(pro):
    """Read at midday again, against fixed hours: times read off the real clock would wrap
    around midnight, where "a minute ago" is yesterday."""

    today = timezone.localdate()
    midday = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
    just_ended = build_event(
        pro, start_date=today, end_date=today, start_time=time(0, 0), end_time=time(11, 59)
    )
    just_ended.save()
    still_ongoing = build_event(
        pro, start_date=today, end_date=today, start_time=time(0, 0), end_time=time(12, 1)
    )
    still_ongoing.save()

    with patch("django.utils.timezone.now", return_value=midday):
        assert list(Event.objects.past()) == [just_ended]
        assert list(Event.objects.upcoming()) == [still_ongoing]


@pytest.mark.django_db
def test_past_and_upcoming_end_an_event_without_hours_with_its_last_day(pro):
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    late_evening = timezone.localtime().replace(hour=23, minute=59, second=0, microsecond=0)
    no_hours = {"start_time": None, "end_time": None}
    ended = build_event(pro, start_date=yesterday, end_date=yesterday, **no_hours)
    ended.save()
    ongoing = build_event(pro, start_date=today, end_date=today, **no_hours)
    ongoing.save()

    with patch("django.utils.timezone.now", return_value=late_evening):
        assert list(Event.objects.past()) == [ended]
        assert list(Event.objects.upcoming()) == [ongoing]
        assert ended.has_ended is True
        assert ongoing.has_ended is False


@pytest.mark.django_db
@pytest.mark.parametrize(
    "times",
    [{"start_time": None}, {"end_time": None}],
    ids=["no start time", "no end time"],
)
def test_an_event_has_both_hours_or_none(pro, times):
    with pytest.raises(ValidationError):
        build_event(pro, **times).save()


@pytest.mark.django_db
def test_past_and_upcoming_read_the_end_in_the_time_zone_of_the_event(pro):
    """At midday in Paris, it is 6:00 or 7:00 in Martinique and 14:00 or 15:00 in La Réunion,
    depending on daylight saving time: read on Paris time, both events would land on the wrong
    side."""

    today = timezone.localdate()
    midday = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
    martinique = build_event(
        pro,
        start_date=today,
        end_date=today,
        start_time=time(0, 0),
        end_time=time(8, 0),
        time_zone=TimeZone.MARTINIQUE,
    )
    martinique.save()
    reunion = build_event(
        pro,
        start_date=today,
        end_date=today,
        start_time=time(0, 0),
        end_time=time(13, 0),
        time_zone=TimeZone.REUNION,
    )
    reunion.save()

    with patch("django.utils.timezone.now", return_value=midday):
        assert list(Event.objects.past()) == [reunion]
        assert list(Event.objects.upcoming()) == [martinique]


@pytest.mark.django_db
def test_approved_returns_only_the_validated_events(pro):
    approved = build_event(pro, status=Event.Status.APPROVED)
    approved.save()
    build_event(pro, status=Event.Status.REJECTED).save()
    build_event(pro).save()

    assert list(Event.objects.approved()) == [approved]


@pytest.mark.django_db
def test_an_ungeocoded_physical_event_cannot_be_approved(pro):
    """Nothing may go live on a map without coordinates: the admin has to geocode it first."""

    event = build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        address="Salle des fêtes, derrière la mairie",
        status=Event.Status.APPROVED,
    )

    with pytest.raises(ValidationError):
        event.save()


@pytest.mark.django_db
def test_a_physical_event_naming_neither_address_nor_venue_cannot_be_approved(pro):
    """Coordinates alone put a pin on a map with nothing to read next to it."""

    event = build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        longitude=2.371699,
        latitude=48.833436,
        status=Event.Status.APPROVED,
    )

    with pytest.raises(ValidationError):
        event.save()


@pytest.mark.django_db
def test_a_geocoded_venue_can_be_approved_without_a_street_address(pro):
    event = build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        poi_name="Station F",
        city="Paris 13e Arrondissement",
        cog_code="75113",
        longitude=2.371699,
        latitude=48.833436,
        status=Event.Status.APPROVED,
    )
    event.save()

    assert list(Event.objects.approved()) == [event]


@pytest.mark.django_db
def test_a_geocoded_physical_event_can_be_approved(event):
    event.status = Event.Status.APPROVED
    event.save()

    assert list(Event.objects.approved()) == [event]


@pytest.mark.django_db
def test_an_online_event_can_be_approved_without_coordinates(pro):
    event = build_event(pro, status=Event.Status.APPROVED)
    event.save()

    assert event.latitude is None
    assert list(Event.objects.approved()) == [event]


@pytest.mark.django_db
def test_has_ended_is_false_before_the_end_date(pro):
    tomorrow = timezone.localdate() + timedelta(days=1)

    event = build_event(pro, start_date=tomorrow, end_date=tomorrow)

    assert event.has_ended is False


@pytest.mark.django_db
def test_has_ended_is_true_after_the_end_date(pro):
    yesterday = timezone.localdate() - timedelta(days=1)

    event = build_event(pro, start_date=yesterday, end_date=yesterday)

    assert event.has_ended is True


@pytest.mark.django_db
def test_has_ended_checks_the_time_when_the_event_ends_today(pro):
    """A date-only comparison would miss this: the event ends today, earlier than now. The
    clock is frozen at midday, so "earlier than now" holds whatever the hour of the run."""
    today = timezone.localdate()
    midday = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)

    event = build_event(
        pro, start_date=today, end_date=today, start_time=time(0, 0), end_time=time(0, 1)
    )

    with patch("django.utils.timezone.now", return_value=midday):
        assert event.has_ended is True


@pytest.mark.django_db
def test_has_ended_reads_the_end_in_the_time_zone_of_the_event(pro):
    """Same clocks as for `past` and `upcoming`: 6:00 or 7:00 in Martinique, 14:00 or 15:00
    in La Réunion."""
    today = timezone.localdate()
    midday = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
    same_day = {"start_date": today, "end_date": today, "start_time": time(0, 0)}

    martinique = build_event(pro, **same_day, end_time=time(8, 0), time_zone=TimeZone.MARTINIQUE)
    reunion = build_event(pro, **same_day, end_time=time(13, 0), time_zone=TimeZone.REUNION)

    with patch("django.utils.timezone.now", return_value=midday):
        assert martinique.has_ended is False
        assert reunion.has_ended is True


@pytest.mark.django_db
def test_an_event_is_on_paris_time_unless_told_otherwise(pro):
    event = build_event(pro)
    event.save()

    assert event.time_zone == TimeZone.PARIS


@pytest.mark.django_db
def test_an_online_event_keeps_the_time_zone_it_was_given(pro):
    event = build_event(pro, time_zone=TimeZone.MARTINIQUE)
    event.save()

    assert event.time_zone == TimeZone.MARTINIQUE


def physical_event_in_la_reunion(pro, **overrides):
    return build_event(
        pro,
        location_type=Event.LocationType.PHYSICAL,
        address="1 rue de Paris",
        postal_code="97400",
        city="Saint-Denis",
        **overrides,
    )


@pytest.mark.django_db
def test_a_physical_event_left_on_paris_time_takes_the_time_zone_of_its_postal_code(pro):
    """Paris is never chosen, only left as it is: the place decides."""
    event = physical_event_in_la_reunion(pro, time_zone=TimeZone.PARIS)
    event.save()

    assert event.time_zone == TimeZone.REUNION


@pytest.mark.django_db
def test_a_physical_event_keeps_the_time_zone_it_was_given(pro):
    event = physical_event_in_la_reunion(pro, time_zone=TimeZone.MAYOTTE)
    event.save()

    assert event.time_zone == TimeZone.MAYOTTE


def test_time_zone_label_stays_silent_on_paris_time():
    assert Event(time_zone=TimeZone.PARIS).time_zone_label == ""


def test_time_zone_label_names_any_other_time_zone():
    assert Event(time_zone=TimeZone.REUNION).time_zone_label == "heure de La Réunion"


@pytest.mark.django_db
def test_is_approved_is_true_only_once_the_event_is_validated(pro):
    assert build_event(pro, status=Event.Status.APPROVED).is_approved is True
    assert build_event(pro, status=Event.Status.PENDING).is_approved is False
    assert build_event(pro, status=Event.Status.REJECTED).is_approved is False


@pytest.mark.django_db
def test_event_history_records_the_validation(event):
    event.status = Event.Status.APPROVED
    event.save()

    assert event.history.count() == 2
    assert event.history.first().status == Event.Status.APPROVED
    assert event.history.last().status == Event.Status.PENDING


@pytest.mark.django_db
def test_event_slug_is_built_from_its_title(pro):
    event = build_event(pro, title="Salon des métiers du numérique")
    event.save()

    assert event.slug == "salon-des-metiers-du-numerique"


@pytest.mark.django_db
def test_event_slug_suffixes_a_title_already_taken(pro):
    build_event(pro, title="Portes ouvertes").save()

    second = build_event(pro, title="Portes ouvertes")
    second.save()

    assert second.slug == "portes-ouvertes-2"


@pytest.mark.django_db
def test_event_slug_never_moves_once_written(pro):
    """An indexed URL outlives a corrected title."""
    event = build_event(pro, title="Portes ouvertes")
    event.save()

    event.title = "Portes ouvertes 2026"
    event.save()

    assert event.slug == "portes-ouvertes"


@pytest.mark.django_db
def test_event_slug_falls_back_when_the_title_slugifies_to_nothing(pro):
    event = build_event(pro, title="★★★")
    event.save()

    assert event.slug == "evenement"


@pytest.mark.django_db(transaction=True)
def test_event_slug_steps_aside_when_a_concurrent_creation_wins_the_insert(pro):
    """A twin lands after this event's validation, so nothing but the unique index can catch
    it. It is committed by another connection, which is what a real race looks like."""

    def create_the_twin_elsewhere(sender, instance, **kwargs):
        pre_save.disconnect(create_the_twin_elsewhere, sender=Event)
        thread = threading.Thread(target=_commit_twin, args=(pro,))
        thread.start()
        thread.join()

    def _commit_twin(pro):
        build_event(pro, title="Portes ouvertes").save()
        connection.close()

    pre_save.connect(create_the_twin_elsewhere, sender=Event)
    try:
        event = build_event(pro, title="Portes ouvertes")
        event.save()
    finally:
        pre_save.disconnect(create_the_twin_elsewhere, sender=Event)

    assert event.slug == "portes-ouvertes-2"
    assert Event.objects.filter(slug="portes-ouvertes").count() == 1
    assert Event.objects.count() == 2


@pytest.mark.django_db
def test_pending_returns_only_the_events_awaiting_validation(pro):
    waiting = build_event(pro)
    waiting.save()
    build_event(pro, status=Event.Status.APPROVED).save()
    build_event(pro, status=Event.Status.REJECTED).save()

    assert list(Event.objects.pending()) == [waiting]


def _staff(email, **fields):
    return User.objects.create_user(
        username=email,
        email=email,
        first_name="Ada",
        last_name="Moderatrice",
        is_staff=True,
        **fields,
    )


def _author(structure_type):
    email = f"{structure_type}@example.com"
    author = Pro(
        username=email,
        email=email,
        first_name="Léa",
        last_name="Autrice",
        structure_type=structure_type,
    )
    author.save()
    return author


@pytest.mark.django_db
def test_visible_to_hides_an_event_awaiting_validation_from_everyone_but_its_author(
    pro, beneficiary, settings
):
    """And but its moderators: the staff of the team following her type of structure."""
    pro.structure_type = Pro.StructureType.ASSOCIATION
    pro.save()
    settings.COALITION_ASSOCIATION_RECIPIENTS = ["staff@example.com"]
    waiting = build_event(pro)
    waiting.save()

    assert list(Event.objects.visible_to(pro)) == [waiting]
    assert list(Event.objects.visible_to(_staff("staff@example.com"))) == [waiting]
    assert not Event.objects.visible_to(_staff("other-team@example.com")).exists()
    assert not Event.objects.visible_to(beneficiary).exists()
    assert not Event.objects.visible_to(AnonymousUser()).exists()


@pytest.mark.django_db
def test_moderated_by_gives_a_moderator_the_events_of_the_teams_she_belongs_to(settings):
    settings.COALITION_SCHOOL_RECIPIENTS = ["staff@example.com"]
    school_event = build_event(_author(Pro.StructureType.SCHOOL))
    school_event.save()
    build_event(_author(Pro.StructureType.COMPANY)).save()

    assert list(Event.objects.moderated_by(_staff("staff@example.com"))) == [school_event]


@pytest.mark.django_db
def test_moderated_by_gives_a_moderator_the_events_she_created(moderator_pro):
    """Whatever her type of structure: no team may follow it."""
    own_event = build_event(moderator_pro)
    own_event.save()
    build_event(_author(Pro.StructureType.COMPANY)).save()

    assert list(Event.objects.moderated_by(moderator_pro)) == [own_event]


@pytest.mark.django_db
def test_only_a_pro_proposes_an_event(training_ambassador):
    with pytest.raises(ValidationError) as error:
        build_event(training_ambassador).save()

    assert "created_by" in error.value.message_dict


@pytest.mark.django_db
def test_moderated_by_gives_a_superuser_every_event(pro):
    """Those of a pro who never gave her type of structure included: no team follows them."""
    build_event(pro).save()
    build_event(_author(Pro.StructureType.COMPANY)).save()

    assert Event.objects.moderated_by(_staff("admin@example.com", is_superuser=True)).count() == 2


@pytest.mark.django_db
def test_visible_to_shows_an_approved_event_to_anyone(pro):

    approved = build_event(pro, status=Event.Status.APPROVED)
    approved.save()

    assert list(Event.objects.visible_to(AnonymousUser())) == [approved]


@pytest.mark.django_db
def test_visible_to_hides_a_rejected_event_from_its_author(pro):
    """Only the moderation team sees what it turned down."""

    build_event(pro, status=Event.Status.REJECTED).save()

    assert not Event.objects.visible_to(pro).exists()


@pytest.mark.django_db
def test_visible_to_asks_the_database_once(pro, django_assert_num_queries):
    """Nobody is fetched to find out whether the visitor is a pro: her own id is the key."""

    build_event(pro, status=Event.Status.APPROVED).save()

    with django_assert_num_queries(1):
        list(Event.objects.visible_to(pro))


@pytest.mark.django_db
def test_is_organized_by_recognises_the_pro_who_submitted_the_event(pro, beneficiary):
    event = build_event(pro)
    event.save()

    assert event.is_organized_by(pro)
    assert not event.is_organized_by(beneficiary)
    assert not event.is_organized_by(AnonymousUser())


@pytest.mark.django_db
@pytest.mark.parametrize(
    "audience, target_roles",
    [
        (Event.Audience.TARGETED, []),
        (Event.Audience.EVERYONE, [Event.TargetRole.PRO]),
    ],
)
def test_only_a_targeted_event_names_its_target_roles(pro, audience, target_roles):
    with pytest.raises(ValidationError):
        build_event(pro, audience=audience, target_roles=target_roles).save()


@pytest.mark.django_db
def test_an_event_for_everyone_is_open_to_anyone(pro):
    assert build_event(pro).is_open_to(AnonymousUser())


@pytest.mark.django_db
@pytest.mark.parametrize(
    "target_role, status, open_to",
    [
        (Event.TargetRole.APPROVED_TRAINING_AMBASSADOR, "approved", True),
        (Event.TargetRole.APPROVED_TRAINING_AMBASSADOR, "pending", False),
        (Event.TargetRole.PENDING_TRAINING_AMBASSADOR, "pending", True),
        (Event.TargetRole.PENDING_TRAINING_AMBASSADOR, "rejected", False),
    ],
)
def test_a_targeted_event_tells_the_training_ambassadors_apart_by_their_status(
    pro, training_ambassador, target_role, status, open_to
):
    training_ambassador.training_ambassador_status = status
    event = build_event(pro, audience=Event.Audience.TARGETED, target_roles=[target_role])

    assert event.is_open_to(training_ambassador) is open_to


@pytest.mark.django_db
def test_a_targeted_event_is_open_to_the_roles_it_names_only(pro, beneficiary):
    event = build_event(
        pro, audience=Event.Audience.TARGETED, target_roles=[Event.TargetRole.BENEFICIARY]
    )

    assert event.is_open_to(beneficiary)
    assert not event.is_open_to(pro)
    assert not event.is_open_to(AnonymousUser())

    event.target_roles = [Event.TargetRole.PRO]

    assert event.is_open_to(pro)
    assert not event.is_open_to(beneficiary)


@pytest.mark.parametrize(
    "overrides, takes_them",
    [
        ({"audience": Event.Audience.TARGETED}, True),
        ({"audience": Event.Audience.EVERYONE, "target_roles": []}, False),
        ({"audience": Event.Audience.TARGETED, "access_type": Event.AccessType.OPEN}, False),
        (
            {
                "audience": Event.Audience.TARGETED,
                "start_date": date(2020, 1, 1),
                "end_date": date(2020, 1, 1),
            },
            False,
        ),
    ],
)
def test_only_an_upcoming_targeted_event_with_access_control_takes_registrations(
    overrides, takes_them
):
    event = build_event(
        None,
        **{
            "access_type": Event.AccessType.REGISTRATION,
            "target_roles": [Event.TargetRole.BENEFICIARY],
            **overrides,
        },
    )

    assert event.takes_registrations is takes_them


@pytest.mark.parametrize(
    "target_roles, label",
    [
        (["pro"], "aux membres de la coalition"),
        (
            ["beneficiary", "approved_training_ambassador", "pro"],
            "aux bénéficiaires, aux ambassadrices validées et aux membres de la coalition",
        ),
        (
            ["approved_training_ambassador", "pending_training_ambassador"],
            "aux ambassadrices étudiantes",
        ),
    ],
)
def test_reserved_to_label_names_the_roles_a_targeted_event_is_for(target_roles, label):
    event = Event(audience=Event.Audience.TARGETED, target_roles=target_roles)

    assert event.reserved_to_label == label


@pytest.mark.django_db
def test_an_event_without_author_is_organized_by_nobody(school):
    """A visitor has no id either: that is no reason to take her for its author."""
    event = build_event(None, school=school, status=Event.Status.APPROVED)
    event.save()

    assert not event.is_organized_by(AnonymousUser())


@pytest.mark.django_db
def test_visible_to_hides_a_pending_event_without_author_from_a_visitor(school):
    build_event(None, school=school).save()

    assert not Event.objects.visible_to(AnonymousUser()).exists()


@pytest.mark.django_db
def test_moderated_by_gives_the_training_ambassador_team_the_school_open_houses(school, settings):
    settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS = ["training@example.com"]
    settings.COALITION_SCHOOL_RECIPIENTS = ["staff@example.com"]
    open_house = build_event(None, school=school, status=Event.Status.APPROVED)
    open_house.save()
    build_event(_author(Pro.StructureType.COMPANY), school=school).save()

    assert list(Event.objects.moderated_by(_staff("training@example.com"))) == [open_house]
    assert not Event.objects.moderated_by(_staff("staff@example.com")).exists()


@pytest.mark.django_db
def test_a_school_open_house_is_an_event_of_a_school_without_author(pro, school):
    """A pro's event at a school has an author: the school's own, some day."""
    open_house = build_event(None, school=school)
    open_house.save()
    at_a_school = build_event(pro, school=school)
    at_a_school.save()
    build_event(pro).save()

    assert list(Event.objects.school_open_houses()) == [open_house]
    assert open_house.is_school_open_house
    assert not at_a_school.is_school_open_house


@pytest.mark.django_db
def test_fill_from_writes_the_funnel_answers_onto_the_columns(pro):
    event = Event(created_by=pro)
    event.fill_from(valid_forms())

    assert event.title == "Salon des métiers du numérique"
    assert event.subcategory == Event.Subcategory.SALON
    assert event.city == "Amiens"
    assert event.price == 0


@pytest.mark.django_db
def test_fill_from_leaves_out_the_answers_that_are_not_columns(pro):
    """`pricing` is the branch she answered and `address_api_down` how the address was
    obtained: neither is a field on the event."""

    event = Event(created_by=pro)
    event.fill_from(valid_forms())

    assert not hasattr(event, "pricing")
    assert not hasattr(event, "address_api_down")


def test_subcategory_sorted_choices_are_alphabetical_with_other_last():
    """Accents do not decide the order — "Cérémonie" comes before "Conférence" — and "Autre"
    closes the list wherever the alphabet would have put it."""

    assert [str(label) for _, label in Event.Subcategory.sorted_choices()] == [
        "Afterwork",
        "Atelier",
        "Cérémonie",
        "Conférence",
        "Forum de l'emploi",
        "Hackathon",
        "Job dating",
        "Learning expédition",
        "Portes ouvertes",
        "Salon",
        "Speed dating",
        "Table ronde",
        "Vis-ma-vie",
        "Visite",
        "Webinaire d'info",
        "Autre",
    ]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "cog_code, postal_code, expected",
    [("29019", "29200", "29"), ("", "20000", "2A"), ("97411", "97400", "974"), ("", "", "")],
)
def test_saving_an_event_derives_its_department(pro, cog_code, postal_code, expected):
    event = build_event(pro, cog_code=cog_code, postal_code=postal_code)
    event.save()

    assert event.department_code == expected


@pytest.mark.django_db
def test_in_departments_keeps_the_online_events_which_happen_anywhere(pro):
    brest = build_event(pro, location_type=Event.LocationType.PHYSICAL, cog_code="29019")
    brest.save()
    online = build_event(pro)
    online.save()
    build_event(pro, location_type=Event.LocationType.PHYSICAL, cog_code="75056").save()

    assert set(Event.objects.in_departments(["29"])) == {brest, online}
    assert Event.objects.in_departments([]).count() == 3


@pytest.mark.django_db
def test_with_location_types_keeps_only_the_given_ones_and_all_without_any(pro):
    online = build_event(pro)
    online.save()
    build_event(pro, location_type=Event.LocationType.PHYSICAL).save()

    assert list(Event.objects.with_location_types([Event.LocationType.ONLINE])) == [online]
    assert Event.objects.with_location_types([]).count() == 2


@pytest.mark.django_db
def test_in_subcategories_keeps_any_of_them_and_every_event_without_any(pro):
    workshop = build_event(pro, subcategory=Event.Subcategory.WORKSHOP)
    workshop.save()
    free_text = build_event(pro, subcategory="Rencontre d'anciennes")
    free_text.save()
    build_event(pro, subcategory=Event.Subcategory.HACKATHON).save()

    picked = [Event.Subcategory.WORKSHOP, Event.Subcategory.OTHER]
    assert set(Event.objects.in_subcategories(picked)) == {workshop, free_text}
    assert Event.objects.in_subcategories([]).count() == 3


@pytest.mark.django_db
@pytest.mark.parametrize(
    "date_from, date_to, expected",
    [
        (date(2026, 9, 14), date(2026, 9, 20), {"Chevauche le début", "Dedans"}),
        (date(2026, 9, 18), None, {"Dedans", "Après"}),
        (None, date(2026, 9, 14), {"Chevauche le début"}),
        (None, None, {"Chevauche le début", "Dedans", "Après"}),
        (date(2026, 9, 14), date(2026, 9, 13), set()),
    ],
)
def test_overlapping_keeps_the_events_sharing_a_day_with_the_range(
    pro, date_from, date_to, expected
):
    for title, start, end in [
        ("Chevauche le début", date(2026, 9, 12), date(2026, 9, 14)),
        ("Dedans", date(2026, 9, 18), date(2026, 9, 19)),
        ("Après", date(2026, 9, 25), date(2026, 9, 25)),
    ]:
        build_event(pro, title=title, start_date=start, end_date=end).save()

    found = Event.objects.overlapping(date_from, date_to)
    assert {event.title for event in found} == expected


@pytest.mark.django_db
def test_free_keeps_the_events_costing_nothing(pro):
    free = build_event(pro)
    free.save()
    build_event(pro, price=Decimal("5")).save()

    assert list(Event.objects.free()) == [free]


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["title", "organizer", "description"])
def test_search_looks_into_the_title_the_organizer_and_the_description(pro, field):
    build_event(pro, **{field: "Cybersécurité"}).save()
    build_event(pro, title="Autre événement").save()

    assert Event.objects.search("cybersecurite").count() == 1


@pytest.mark.django_db
def test_search_ranks_the_title_above_the_organizer_above_the_description(pro):
    build_event(pro, title="Dans la description", description="Atelier de cybersécurité").save()
    build_event(pro, title="Chez l'organisateur", organizer="Cybersécurité SA").save()
    build_event(pro, title="Cybersécurité").save()

    found = Event.objects.search("cybersécurité").order_by("-relevance")

    assert [event.title for event in found] == [
        "Cybersécurité",
        "Chez l'organisateur",
        "Dans la description",
    ]


@pytest.mark.django_db
def test_most_relevant_first_breaks_ties_by_the_nearest_start(pro):
    today = timezone.localdate()
    for title, days in [("Atelier web lointain", 60), ("Atelier web proche", 5)]:
        start = today + timedelta(days=days)
        build_event(pro, title=title, start_date=start, end_date=start).save()
    build_event(pro, title="Atelier", description="Du web").save()

    found = Event.objects.search("web").most_relevant_first()

    assert [event.title for event in found] == [
        "Atelier web proche",
        "Atelier web lointain",
        "Atelier",
    ]
