from django.db import models
from django.utils.translation import gettext_lazy as _

from .profile import Profile
from .user import User


class Beneficiary(Profile):
    birth_date = models.DateField(null=True, blank=True, verbose_name=_("date de naissance"))
    has_requested_training_ambassador = models.BooleanField(
        default=False, verbose_name=_("a demandé à être mise en contact avec une ambassadrice")
    )
    skip_saved_job_posting_removal_modal = models.BooleanField(
        default=False,
        verbose_name=_("ne veut plus confirmer le retrait d’une offre de ses favoris"),
    )
    skip_clicked_job_posting_removal_modal = models.BooleanField(
        default=False,
        verbose_name=_("ne veut plus confirmer le retrait d’une candidature de son suivi"),
    )

    class Meta:
        verbose_name = _("bénéficiaire")
        verbose_name_plural = _("bénéficiaires")

    @property
    def is_registered_for_mentoring(self):
        return bool(self.user.jobirl_user_id) or self.has_legal_representative_authorization

    @property
    def has_legal_representative_authorization(self):
        return hasattr(self, "legal_representative_authorization")

    def save(self, *args, **kwargs):
        if self._state.adding:
            self.user.civility = User.Civility.MADAME
        super().save(*args, **kwargs)

    def soft_delete(self):
        self.birth_date = None
        self._forget_legal_representative()
        self.makeuse_projects.all().delete()
        super().soft_delete()

    def _forget_legal_representative(self):
        if self.has_legal_representative_authorization:
            self.legal_representative_authorization.proof_pdf.delete(save=False)
            self.legal_representative_authorization.delete()
