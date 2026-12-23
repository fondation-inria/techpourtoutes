from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.translation import gettext_lazy as _

from ..school import School
from ..structure_type import StructureType

# Created by migration 0056, which keeps its own copy of the name.
EVENT_MODERATOR_GROUP_NAME = "Chargée de mission"


class ProRole(models.Model):
    """What a pro answered and what she may do, on the account of whoever holds the role."""

    class Engagement(models.TextChoices):
        MENTOR = "mentor", _("mentorer")
        INTERNSHIPS = "internships", _("accueillir une stagiaire")
        WORK_AMBASSADOR = "work_ambassador", _("pitcher son métier")
        SPONSOR = "sponsor", _("devenir mécène")
        WORKSHOPS = "workshops", _("organiser un atelier")
        MOBILIZE_STRUCTURE = "mobilize_structure", _("engager sa structure")

    StructureType = StructureType

    WITHOUT_STRUCTURE = (StructureType.RETIRED, StructureType.JOBLESS)
    REPEATABLE_ENGAGEMENTS = (Engagement.SPONSOR, Engagement.WORKSHOPS)

    is_pro = models.BooleanField(default=False, verbose_name=_("est une pro"))
    structure_type = models.CharField(
        max_length=30,
        choices=StructureType.choices,
        blank=True,
        verbose_name=_("type de structure"),
    )
    structure_name = models.CharField(
        max_length=255, blank=True, verbose_name=_("nom de la structure")
    )
    structure_school = models.ForeignKey(
        School,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pros",
        verbose_name=_("établissement lié"),
    )
    job_title = models.CharField(max_length=255, blank=True, verbose_name=_("métier"))
    engagements = ArrayField(
        models.CharField(max_length=30, choices=Engagement.choices),
        default=list,
        blank=True,
        verbose_name=_("engagements"),
    )

    class Meta:
        abstract = True

    def add_engagement(self, engagement):
        engagement = str(engagement)
        if engagement not in self.engagements:
            self.engagements.append(engagement)

    @property
    def is_work_ambassador(self):
        return self.Engagement.WORK_AMBASSADOR in self.engagements

    @property
    def is_only_work_ambassador(self):
        return self.engagements == [self.Engagement.WORK_AMBASSADOR]

    @property
    def has_workshops(self):
        return self.Engagement.WORKSHOPS in self.engagements

    @property
    def has_internships(self):
        return self.Engagement.INTERNSHIPS in self.engagements

    @property
    def is_event_moderator(self):
        return self.is_superuser or self.groups.filter(name=EVENT_MODERATOR_GROUP_NAME).exists()

    @property
    def default_event_organizer(self):
        """A Chargée de mission proposes events on behalf of others"""
        if self.is_event_moderator:
            return ""
        return self.structure_name
