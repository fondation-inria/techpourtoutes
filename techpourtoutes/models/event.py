from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.core.validators import MinValueValidator, URLValidator
from django.db import models
from django.db.models.functions import Coalesce
from django.template.defaultfilters import floatformat
from django.templatetags.static import static
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from ..utils.full_text_search import search_vector
from ..utils.object_storage import public_storage
from ..utils.structure_type_teams import (
    moderates_school_open_houses,
    structure_types_followed_by,
)
from ..utils.territories import department_code
from ..utils.text import strip_accents
from ..utils.time_zones import TimeZone, time_zone_for
from .base import BaseModel, BaseQuerySet
from .mixins import SearchableQuerySetMixin, SlugFromTitleMixin
from .school import School
from .user import User

# The instant an event ends: its end date and time, or the end of that day, read on its own clock.
_ENDS_AT = models.Func(
    models.Func(
        models.F("end_date"),
        Coalesce(models.F("end_time"), models.Value(time.max)),
        template="(%(expressions)s)",
        arg_joiner=" + ",
        output_field=models.DateTimeField(),
    ),
    models.F("time_zone"),
    template="(%(expressions)s)",
    arg_joiner=" AT TIME ZONE ",
    output_field=models.DateTimeField(),
)

_SCHOOL_OPEN_HOUSE = models.Q(school__isnull=False, created_by__isnull=True)


class EventQuerySet(SearchableQuerySetMixin, BaseQuerySet):
    def approved(self):
        return self.filter(status=Event.Status.APPROVED)

    def pending(self):
        return self.filter(status=Event.Status.PENDING)

    def school_open_houses(self):
        return self.filter(_SCHOOL_OPEN_HOUSE)

    def visible_to(self, user):
        """An event awaiting validation is still a draft: only the pro who submitted it and
        those who moderate it may open it."""
        visible = self.filter(
            models.Q(status=Event.Status.APPROVED)
            | models.Q(status=Event.Status.PENDING, created_by__isnull=False, created_by=user.pk)
        )
        if user.is_staff:
            return visible | self.moderated_by(user)
        return visible

    def moderated_by(self, user):
        """A superuser moderates every event; anyone else only those of the pros whose team
        lists her address, the events she created herself, and the training ambassador team the
        schools' open houses too."""
        if user.is_superuser:
            return self
        moderated = models.Q(
            created_by__structure_type__in=structure_types_followed_by(user.email)
        ) | models.Q(created_by=user.pk)
        if moderates_school_open_houses(user.email):
            moderated |= _SCHOOL_OPEN_HOUSE
        return self.filter(moderated)

    def past(self):
        return self.alias(ends_at=_ENDS_AT).filter(ends_at__lt=timezone.now())

    def upcoming(self):
        """An event that has started but not ended yet is still to come."""
        return self.alias(ends_at=_ENDS_AT).filter(ends_at__gte=timezone.now())

    def in_category(self, category):
        return self._within(Event.SUBCATEGORIES[category])

    def in_subcategory(self, subcategory):
        return self._within([subcategory])

    def in_subcategories(self, subcategories):
        if not subcategories:
            return self
        return self._within(subcategories)

    def in_departments(self, codes):
        """An online event happens anywhere, so a department never leaves it out."""
        if not codes:
            return self
        return self.filter(
            models.Q(location_type=Event.LocationType.ONLINE) | models.Q(department_code__in=codes)
        )

    def with_location_types(self, location_types):
        if not location_types:
            return self
        return self.filter(location_type__in=location_types)

    def overlapping(self, date_from, date_to):
        """The events sharing at least a day with the range; either end may be left open."""
        if date_from and date_to and date_to < date_from:
            return self.none()
        overlapping = self
        if date_from:
            overlapping = overlapping.filter(end_date__gte=date_from)
        if date_to:
            overlapping = overlapping.filter(start_date__lte=date_to)
        return overlapping

    def free(self):
        return self.filter(price=0)

    def most_relevant_first(self):
        """After `search()`: ties go to the nearest."""
        return self.order_by("-relevance", "start_date", "start_time")

    def _within(self, subcategories):
        """`OTHER` also brings back the free text typed when no subcategory fits."""
        match = models.Q(subcategory__in=subcategories)
        if Event.Subcategory.OTHER in subcategories:
            match |= ~models.Q(subcategory__in=Event.Subcategory.values)
        return self.filter(match)


class Event(SlugFromTitleMixin, BaseModel):
    SLUG_FALLBACK = "evenement"

    class Category(models.TextChoices):
        INFORMATION = "information", _("Information")
        EMPLOYMENT = "employment", _("Emploi")
        GUIDANCE = "guidance", _("Orientation")
        SOCIAL = "social", _("Convivial")

    class Subcategory(models.TextChoices):
        CONFERENCE = "conference", _("Conférence")
        WORKSHOP = "workshop", _("Atelier")
        WEBINAR = "webinar", _("Webinaire d'info")
        ROUND_TABLE = "round_table", _("Table ronde")
        JOB_FAIR = "job_fair", _("Forum de l'emploi")
        SPEED_DATING = "speed_dating", _("Speed dating")
        JOB_DATING = "job_dating", _("Job dating")
        SALON = "salon", _("Salon")
        OPEN_HOUSE = "open_house", _("Portes ouvertes")
        LEARNING_EXPEDITION = "learning_expedition", _("Learning expédition")
        VISIT = "visit", _("Visite")
        JOB_SHADOWING = "job_shadowing", _("Vis-ma-vie")
        AFTERWORK = "afterwork", _("Afterwork")
        CEREMONY = "ceremony", _("Cérémonie")
        HACKATHON = "hackathon", _("Hackathon")
        OTHER = "other", _("Autre")

        @classmethod
        def sorted_choices(cls):
            """The order a select offers them in: alphabetical, accents ignored, with "Autre"
            last — it is the prompt for what the list does not hold, not a type among them."""
            listed = [choice for choice in cls.choices if choice[0] != cls.OTHER]
            listed.sort(key=lambda choice: strip_accents(str(choice[1])).lower())
            return [*listed, (cls.OTHER.value, cls.OTHER.label)]

    SUBCATEGORIES = {
        Category.INFORMATION: (
            Subcategory.CONFERENCE,
            Subcategory.WORKSHOP,
            Subcategory.WEBINAR,
            Subcategory.ROUND_TABLE,
        ),
        Category.EMPLOYMENT: (
            Subcategory.JOB_FAIR,
            Subcategory.SPEED_DATING,
            Subcategory.JOB_DATING,
        ),
        Category.GUIDANCE: (
            Subcategory.SALON,
            Subcategory.OPEN_HOUSE,
            Subcategory.LEARNING_EXPEDITION,
            Subcategory.VISIT,
            Subcategory.JOB_SHADOWING,
        ),
        Category.SOCIAL: (
            Subcategory.AFTERWORK,
            Subcategory.CEREMONY,
            Subcategory.OTHER,
            Subcategory.HACKATHON,
        ),
    }

    CATEGORY_COLORS = {
        Category.INFORMATION: "orange",
        Category.EMPLOYMENT: "yellow",
        Category.GUIDANCE: "green",
        Category.SOCIAL: "purple",
    }

    class Audience(models.TextChoices):
        EVERYONE = "everyone", _("Événement ouvert à toutes")
        TARGETED = "targeted", _("Événement restreint")

    class TargetRole(models.TextChoices):
        BENEFICIARY = "beneficiary", _("Bénéficiaires")
        APPROVED_TRAINING_AMBASSADOR = "approved_training_ambassador", _("Ambassadrices validées")
        PENDING_TRAINING_AMBASSADOR = (
            "pending_training_ambassador",
            _("Ambassadrices en attente de validation"),
        )
        PRO = "pro", _("Membres de la coalition")

    class LocationType(models.TextChoices):
        PHYSICAL = "physical", _("En présentiel")
        ONLINE = "online", _("En ligne")

    class AccessType(models.TextChoices):
        OPEN = "open", _("Sans inscription")
        REGISTRATION = "registration", _("Inscription obligatoire")
        CANDIDACY = "candidacy", _("Sur candidature")

    class Status(models.TextChoices):
        PENDING = "pending", _("En attente de validation")
        APPROVED = "approved", _("Validé")
        REJECTED = "rejected", _("Refusé")

    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        limit_choices_to={"is_pro": True},
        related_name="events",
        verbose_name=_("pro"),
    )
    saved_by = models.ManyToManyField(
        "User",
        through="SavedEvent",
        related_name="saved_events",
        verbose_name=_("sauvegardé par"),
    )
    title = models.CharField(verbose_name=_("titre"))
    slug = models.SlugField(max_length=255, unique=True, verbose_name=_("slug"))
    description = models.TextField(blank=True, verbose_name=_("description"))
    # A `Subcategory` value, or the free text typed when none of them fits.
    subcategory = models.CharField(max_length=22, verbose_name=_("sous-catégorie"))
    start_date = models.DateField(verbose_name=_("date de début"))
    end_date = models.DateField(verbose_name=_("date de fin"))
    start_time = models.TimeField(null=True, blank=True, verbose_name=_("heure de début"))
    end_time = models.TimeField(null=True, blank=True, verbose_name=_("heure de fin"))
    time_zone = models.CharField(
        max_length=40,
        choices=TimeZone.choices,
        default=TimeZone.PARIS,
        verbose_name=_("fuseau horaire"),
        help_text=_("Par défaut, un événement en présentiel prend celui de son code postal."),
    )
    location_type = models.CharField(
        max_length=10, choices=LocationType.choices, verbose_name=_("format")
    )
    # A named place from the Géoplateforme POI index. It holds no street address of its own —
    # the two datasets have no join key — so it stands in for `address` rather than completing it.
    poi_name = models.CharField(max_length=255, blank=True, verbose_name=_("nom du lieu"))
    address = models.CharField(max_length=255, blank=True, verbose_name=_("adresse"))
    postal_code = models.CharField(max_length=10, blank=True, verbose_name=_("code postal"))
    city = models.CharField(max_length=100, blank=True, verbose_name=_("commune"))
    cog_code = models.CharField(max_length=10, blank=True, verbose_name=_("COG de la commune"))
    # Derived on save from `cog_code`, or `postal_code` without one.
    department_code = models.CharField(
        max_length=3, blank=True, db_index=True, verbose_name=_("code du département")
    )
    longitude = models.FloatField(null=True, blank=True, verbose_name=_("longitude"))
    latitude = models.FloatField(null=True, blank=True, verbose_name=_("latitude"))
    ban_id = models.CharField(max_length=30, blank=True, verbose_name=_("identifiant BAN"))
    online_url = models.URLField(
        max_length=URLValidator.max_length, blank=True, verbose_name=_("lien de connexion")
    )
    registration_url = models.URLField(
        max_length=URLValidator.max_length, blank=True, verbose_name=_("lien d'inscription")
    )
    access_type = models.CharField(
        max_length=20, choices=AccessType.choices, verbose_name=_("modalité d'inscription")
    )
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name=_("prix"),
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name=_("statut"),
    )
    audience = models.CharField(
        max_length=20,
        choices=Audience.choices,
        default=Audience.EVERYONE,
        verbose_name=_("public"),
    )
    target_roles = ArrayField(
        models.CharField(max_length=30, choices=TargetRole.choices),
        default=list,
        blank=True,
        verbose_name=_("rôles ciblés"),
    )
    organizer = models.CharField(verbose_name=_("organisateur"))
    image = models.FileField(
        max_length=255, blank=True, storage=public_storage, verbose_name=_("visuel")
    )  # Uploaded by the browser straight to the bucket: the column only ever receives its key.
    image_alt = models.CharField(
        max_length=255, blank=True, verbose_name=_("alternative textuelle du visuel")
    )
    image_credit = models.CharField(max_length=255, blank=True, verbose_name=_("crédit du visuel"))
    # The open houses imported from Onisep: re-importing finds them back by school and date.
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="events",
        verbose_name=_("établissement"),
    )
    search_vector = models.GeneratedField(
        expression=search_vector(("title", "A"), ("organizer", "B"), ("description", "C")),
        output_field=SearchVectorField(),
        db_persist=True,
    )

    objects = EventQuerySet.as_manager()
    history = HistoricalRecords(excluded_fields=["search_vector"])

    class Meta:
        verbose_name = _("événement")
        verbose_name_plural = _("événements")
        ordering = ["start_date", "start_time"]
        indexes = [GinIndex(fields=["search_vector"], name="event_search_vector")]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "start_date"],
                condition=_SCHOOL_OPEN_HOUSE,
                name="one_open_house_per_school_and_day",
            ),
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date"))
                | models.Q(end_date=models.F("start_date"), end_time__gte=models.F("start_time")),
                name="event_ends_after_it_starts",
                violation_error_message=_("La fin de l'événement doit suivre son début."),
            ),
            models.CheckConstraint(
                condition=models.Q(start_time__isnull=True, end_time__isnull=True)
                | models.Q(start_time__isnull=False, end_time__isnull=False),
                name="event_has_both_hours_or_none",
                violation_error_message=_(
                    "Un événement a une heure de début et une heure de fin, ou aucune des deux."
                ),
            ),
            # Literal values: a nested class body cannot see the enclosing class namespace.
            models.CheckConstraint(
                condition=~models.Q(status="approved", location_type="physical")
                | models.Q(latitude__isnull=False, longitude__isnull=False),
                name="approved_physical_event_is_geocoded",
                violation_error_message=_(
                    "Un événement en présentiel doit être géocodé avant d'être validé."
                ),
            ),
            models.CheckConstraint(
                condition=~models.Q(status="approved", location_type="physical")
                | ~models.Q(address="", poi_name=""),
                name="approved_physical_event_names_a_place",
                violation_error_message=_(
                    "Un événement en présentiel doit porter une adresse ou un nom de lieu."
                ),
            ),
            models.CheckConstraint(
                condition=models.Q(audience="everyone", target_roles__len=0)
                | models.Q(audience="targeted", target_roles__len__gt=0),
                name="only_a_targeted_event_names_its_target_roles",
                violation_error_message=_(
                    "Un événement restreint, et lui seul, précise à qui il est destiné."
                ),
            ),
        ]

    def __str__(self):
        return self.title

    def clean(self):
        """Paris is never chosen, only left as it is: an event left on it gets its default."""
        if self.time_zone == TimeZone.PARIS:
            self.time_zone = self.default_time_zone

    def save(self, *args, **kwargs):
        self.department_code = department_code(self.cog_code, self.postal_code)
        super().save(*args, **kwargs)

    @property
    def is_school_open_house(self):
        return self.school_id is not None and self.created_by_id is None

    def is_organized_by(self, user):
        return user.is_authenticated and self.created_by_id == user.pk

    @property
    def reserved_to_label(self):
        names = list(dict.fromkeys(f"aux {_role_name(self, role)}" for role in self.target_roles))
        if len(names) == 1:
            return names[0]
        return f"{', '.join(names[:-1])} et {names[-1]}"

    @property
    def takes_registrations(self):
        return (
            self.audience == self.Audience.TARGETED
            and self.access_type != self.AccessType.OPEN
            and not self.has_ended
        )

    def is_open_to(self, user):
        if self.audience == self.Audience.EVERYONE:
            return True
        return user.is_authenticated and bool(self.target_roles_held_by(user))

    def target_roles_held_by(self, user):
        held = _target_roles_of(user)
        return [Event.TargetRole(role) for role in self.target_roles if role in held]

    def fill_from(self, forms):
        """The funnel screens, written onto the columns they collect between them: each says
        for itself which ones those are."""
        for form in forms:
            for field, value in form.event_fields.items():
                setattr(self, field, value)

    @property
    def location_label(self):
        """The POI name stands in for the street: it is what people recognise, and a POI
        never comes with one."""
        return " ".join(filter(None, [self.poi_name or self.address, self.postal_code, self.city]))

    @property
    def subcategory_label(self):
        """The free text stands in for the label when the subcategory is not a listed one."""
        if self.subcategory in self.Subcategory.values:
            return self.Subcategory(self.subcategory).label
        return self.subcategory

    @property
    def category(self):
        return next(
            category
            for category, subcategories in self.SUBCATEGORIES.items()
            if self._listed_subcategory in subcategories
        )

    @property
    def category_label(self):
        return self.Category(self.category).label

    @property
    def category_color(self):
        return self.CATEGORY_COLORS[self.category]

    @property
    def image_url(self):
        """Without a visual of its own, the event displays the default one of its subcategory."""
        if self.image:
            return self.image.url
        return static(f"images/events/{self.category}/{self._listed_subcategory}.webp")

    @property
    def date_range_label(self):
        """ "du 12 au 14 juin 2026": what both dates share is only written once."""
        if self.start_date == self.end_date:
            return f"le {date_format(self.end_date, 'j F Y')}"
        return (
            f"du {date_format(self.start_date, self._range_start_format)} "
            f"au {date_format(self.end_date, 'j F Y')}"
        )

    @property
    def is_approved(self):
        return self.status == Event.Status.APPROVED

    @property
    def default_time_zone(self):
        """What an event gets unless a zone was chosen: a physical one lives on the clock of
        its place."""
        if self.location_type == self.LocationType.PHYSICAL:
            return time_zone_for(self.postal_code)
        return TimeZone.PARIS

    @property
    def time_zone_label(self):
        """Paris time goes without saying: only another clock is named."""
        if self.time_zone == TimeZone.PARIS:
            return ""
        return TimeZone(self.time_zone).label

    @property
    def has_ended(self):
        end = datetime.combine(
            self.end_date, self.end_time or time.max, tzinfo=ZoneInfo(self.time_zone)
        )
        return end < timezone.now()

    @property
    def price_label(self):
        """A no-break space, not an entity: this is text, templates would escape `&nbsp;`."""
        return "gratuit" if not self.price else f"{floatformat(self.price, '-2')} €"

    @property
    def _listed_subcategory(self):
        """Free text is an unlisted subcategory, so it belongs where `OTHER` does."""
        if self.subcategory in self.Subcategory.values:
            return self.subcategory
        return self.Subcategory.OTHER

    @property
    def _range_start_format(self):
        if self.start_date.year != self.end_date.year:
            return "j F Y"
        return "j" if self.start_date.month == self.end_date.month else "j F"


def _target_roles_of(user):
    """A training ambassador only holds the role her status says: rejected, she holds none."""
    status = user.training_ambassador_status if user.is_training_ambassador else None
    held = {
        Event.TargetRole.BENEFICIARY: user.is_beneficiary,
        Event.TargetRole.APPROVED_TRAINING_AMBASSADOR: status
        == User.TrainingAmbassadorStatus.APPROVED,
        Event.TargetRole.PENDING_TRAINING_AMBASSADOR: status
        == User.TrainingAmbassadorStatus.PENDING,
        Event.TargetRole.PRO: user.is_pro,
    }
    return {role for role, holds in held.items() if holds}


def _role_name(event, role):
    ambassador_roles = {
        Event.TargetRole.APPROVED_TRAINING_AMBASSADOR,
        Event.TargetRole.PENDING_TRAINING_AMBASSADOR,
    }
    if role in ambassador_roles and ambassador_roles <= {*event.target_roles}:
        return str(_("ambassadrices étudiantes"))
    return str(Event.TargetRole(role).label).lower()
