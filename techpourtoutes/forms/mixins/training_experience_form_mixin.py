from django.utils.translation import gettext_lazy as _

from ...models import Formation, School, TrainingExperience
from ..validators import validate_selected_formation, validate_selected_school
from .missing_record_mixin import MissingRecordMixin

# The level perimeters, each searched among the records holding its flag.
SCOPES = ("secondary", "higher_ed")


class TrainingExperienceFormMixin(MissingRecordMixin):
    """Resolves the establishment picked in the autocomplete and writes the training.
    The school is always resolved first : it decides the formations offered to the user.
    The hidden fields fed by the search components, as well as the training dates, stay
    declared by the form using the mixin.
    """

    _level = None

    @property
    def school(self):
        """The school picked in the catalogue, once the form is clean."""
        return self._school

    @property
    def school_scopes(self):
        """The perimeters of the school the form holds: the search of another level starts
        empty rather than offer what would be refused. A name typed by hand fits them all."""
        return self._scopes_of(School, "school")

    @property
    def formation_scopes(self):
        """Same as `school_scopes`, for the formation."""
        return self._scopes_of(Formation, "formation")

    def resolve_school(self, queryset):
        if self.school_not_found:
            return
        self._school = queryset.find(self.cleaned_data["school_id"])
        validate_selected_school(self, self._school)

    def resolve_school_for_level(self, level, schools=None):
        """Among `schools` — the whole catalogue by default —, those of the level's perimeter."""
        self._level = level
        schools = School.objects.all() if schools is None else schools
        if level in TrainingExperience.SECONDARY_LEVELS:
            self.resolve_school(schools.secondary())
        elif level in TrainingExperience.HIGHER_ED_LEVELS:
            self.resolve_school(schools.higher_ed())

    def resolve_formation(self, formations=None):
        if self.formation_not_found:
            return
        if formations is None:
            formations = self._formations_for_level()
        if self.school_not_found:
            self._formation = self._picked_formation_in(formations)
        elif self._school:
            self._formation = self._picked_formation_in(formations.taught_at(self._school))

    def validate_free_text(self):
        """A record declared absent from the catalogue must be named in its place."""
        if self.school_not_found and not self.cleaned_data.get("school_label"):
            self.add_error("school_label", _("Le nom de l'établissement est obligatoire."))
        if self.formation_not_found and not self.cleaned_data.get("formation_label"):
            self.add_error("formation_label", _("Le nom de la formation est obligatoire."))

    def save_training(self, experience):
        experience.level = self.cleaned_data["level"]
        experience.formation = self._formation
        experience.school = self._school
        experience.out_of_scope_school_name = self.out_of_scope_school_name
        experience.out_of_scope_formation_name = self.out_of_scope_formation_name
        experience.save()
        return experience

    @staticmethod
    def school_label_for(level, school):
        """The text the autocomplete displayed for this school, per the level's perimeter."""
        if school is None:
            return ""
        if level in TrainingExperience.SECONDARY_LEVELS:
            return school.location_label
        return school.display_label

    def _picked_formation_in(self, formations):
        formation = formations.find(self.cleaned_data["formation_id"])
        validate_selected_formation(self, formation)
        return formation

    def _scopes_of(self, model, record):
        if self[f"{record}_not_found"].value() or not self[f"{record}_id"].value():
            return list(SCOPES)
        found = model.objects.find(self[f"{record}_id"].value())
        return [scope for scope in SCOPES if getattr(found, scope, False)]

    def _formations_for_level(self):
        if self._level in TrainingExperience.SECONDARY_LEVELS:
            return Formation.objects.secondary()
        if self._level in TrainingExperience.HIGHER_ED_LEVELS:
            return Formation.objects.higher_ed()
        return Formation.objects.all()
