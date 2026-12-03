from datetime import time

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from techpourtoutes.models import Event, Pro, School
from techpourtoutes.tasks.send_event_updated_email import send_event_updated_email_task
from techpourtoutes.utils.open_houses import parse_open_houses
from techpourtoutes.utils.territories import department_code

from ..base import BaseService

# Stand-ins when Onisep gives no hours: the event needs some, the page does not show them. The
# whole day, so that it stays upcoming until the day is over.
GENERIC_START_TIME = time(0, 0)
GENERIC_END_TIME = time(23, 59)
# Beyond that, a range is a standing invitation to check the website, not an event.
MAX_DAYS = 7

DESCRIPTION = (
    "{school} t'ouvre ses portes pour que tu puisses découvrir les formations et les locaux. "
    "Tu pourras échanger avec la communauté étudiante, le corps professoral ou le personnel "
    "administratif par exemple.\n\n"
    "C'est une excellente opportunité pour te projeter dans le rythme des cours, la vie "
    "étudiante et t'informer sur les programmes. Nous avons hâte de t'y voir !\n\n"
    "{remark}"
    "Cet événement et sa description ont été générés automatiquement à partir des données de "
    "l'Onisep. Les informations les plus à jour, et en particulier les modalités de "
    "participation, sont disponibles sur le site de l'établissement{url}"
)


class ImportSchoolOpenHouses(BaseService):
    """Turn the open houses Onisep lists for the recommended schools into approved events.
    Onisep is the source of truth: an upcoming open house it no longer lists is deleted, and
    the past ones are left alone. A rejected one is kept, hidden, so that it is found again
    rather than published anew should Onisep list it again."""

    def perform(self) -> None:
        platform = self._platform_pro()
        with transaction.atomic():
            imported = [
                self._upsert(school, open_house, platform)
                for school in self._schools()
                for open_house in self._open_houses(school)
            ]
            gone = (
                platform.events.filter(school__isnull=False)
                .approved()
                .upcoming()
                .exclude(pk__in=[event.pk for event in imported])
            )
            _hand_saves_over(gone, imported)
            gone.delete()

    def _platform_pro(self):
        pro, _ = Pro.objects.get_or_create(
            email=settings.PLATFORM_PRO_EMAIL,
            defaults={"first_name": "Tech pour toutes", "last_name": "Plateforme"},
        )
        return pro

    def _schools(self):
        return (
            School.objects.filter(
                recommended=True, latitude__isnull=False, longitude__isnull=False
            )
            .exclude(open_house_label="")
            .exclude(address="")
        )

    def _open_houses(self, school):
        today = timezone.localdate()
        return [
            open_house
            for open_house in parse_open_houses(school.open_house_label)
            if not open_house.online
            and (open_house.end_date - open_house.start_date).days < MAX_DAYS
            and open_house.end_date >= today
        ]

    def _upsert(self, school, open_house, platform):
        """Only a new open house is approved: a moderator's rejection outlives the import. A
        published one that changed is announced to whoever saved it, as a pro's edit would be."""
        fields = self._event_fields(school, open_house, platform)
        event = (
            Event.objects.select_related("created_by")
            .filter(school=school, start_date=open_house.start_date)
            .first()
        )
        if event and all(getattr(event, name) == value for name, value in fields.items()):
            return event
        event, created = Event.objects.update_or_create(
            school=school,
            start_date=open_house.start_date,
            defaults=fields,
            create_defaults={**fields, "status": Event.Status.APPROVED},
        )
        if not created and event.status == Event.Status.APPROVED:
            _announce_update(event)
        return event

    def _event_fields(self, school, open_house, platform):
        return {
            "created_by": platform,
            "subcategory": Event.Subcategory.OPEN_HOUSE,
            "title": f"{school.name} - Portes ouvertes",
            "organizer": school.name,
            "description": _description(school, open_house),
            "end_date": open_house.end_date,
            "shows_times": open_house.start_time is not None,
            "start_time": open_house.start_time or GENERIC_START_TIME,
            "end_time": open_house.end_time or GENERIC_END_TIME,
            "location_type": Event.LocationType.PHYSICAL,
            "address": school.address,
            "postal_code": school.postal_code,
            "city": school.city,
            "cog_code": school.cog_code,
            "department_code": department_code(school.cog_code, school.postal_code),
            "longitude": school.longitude,
            "latitude": school.latitude,
            "registration_url": open_house.url or school.website,
            "access_type": _access_type(open_house),
            "price": 0,
        }


def _hand_saves_over(gone, imported):
    """A day merged into its neighbours' range is still on: whoever saved it keeps the range."""
    for event in gone:
        absorbing = next(
            (
                kept
                for kept in imported
                if kept.school_id == event.school_id
                and kept.start_date <= event.start_date <= kept.end_date
            ),
            None,
        )
        if absorbing:
            event.saves.exclude(beneficiary__in=absorbing.saved_by.all()).update(event=absorbing)


def _announce_update(event):
    for beneficiary_pk in event.saved_by.values_list("pk", flat=True):
        transaction.on_commit(
            lambda pk=beneficiary_pk: send_event_updated_email_task.delay(
                event_pk=str(event.pk), beneficiary_pk=str(pk)
            )
        )


def _description(school, open_house):
    return DESCRIPTION.format(
        school=school.name,
        remark=_remark(open_house),
        url=f" : {link}" if (link := open_house.url or school.website) else ".",
    )


def _remark(open_house):
    """Onisep's own words on this open house, written as a sentence of the description."""
    if not open_house.remark:
        return ""
    ending = "" if open_house.remark.endswith((".", "!", "?")) else "."
    return f"Précisions de l'établissement : {open_house.remark}{ending}\n\n"


def _access_type(open_house):
    if open_house.needs_registration:
        return Event.AccessType.REGISTRATION
    return Event.AccessType.OPEN
