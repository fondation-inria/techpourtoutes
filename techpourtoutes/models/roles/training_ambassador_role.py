from django.db import models
from django.utils.translation import gettext_lazy as _

from ...utils.school_year import current_school_year_start_date


class TrainingAmbassadorRole(models.Model):
    """A student of a partner school who represents it: never a pro."""

    is_training_ambassador = models.BooleanField(
        default=False, verbose_name=_("est une ambassadrice étudiante")
    )

    class Meta:
        abstract = True

    @property
    def must_complete_her_profile(self):
        """A pro made a training ambassador gave no birth date: she gives it before anything
        else on the site."""
        return self.is_training_ambassador and self.birth_date is None

    @property
    def partner_school_training(self):
        """Her higher-ed training of this school year, when her school offers the
        ambassadorship."""
        return self.training_experiences.filter(
            start_date=current_school_year_start_date(),
            level__in=self.training_experiences.model.HIGHER_ED_LEVELS,
            school__training_ambassador_eligible=True,
        ).first()

    @property
    def may_become_training_ambassador(self):
        """A student of a partner school this year may represent it, unless she is a pro."""
        return (
            not self.is_pro
            and not self.is_training_ambassador
            and self.partner_school_training is not None
        )
