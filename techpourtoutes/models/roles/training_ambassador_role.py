from django.db import models
from django.utils.translation import gettext_lazy as _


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
