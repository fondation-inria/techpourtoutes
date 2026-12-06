from django.db import models
from django.utils.translation import gettext_lazy as _

from ...utils.dates import compute_age

# The programme is for girls younger than that.
BENEFICIARY_AGE_LIMIT = 26


class BeneficiaryRole(models.Model):
    """What a beneficiary asked for, on the account of whoever holds the role."""

    is_beneficiary = models.BooleanField(default=False, verbose_name=_("est une bénéficiaire"))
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
        abstract = True

    @property
    def qualifies_as_beneficiary(self):
        return (
            self.civility == self.Civility.MADAME
            and self.birth_date is not None
            and compute_age(self.birth_date) < BENEFICIARY_AGE_LIMIT
        )

    @property
    def is_registered_for_mentoring(self):
        return bool(self.jobirl_user_id) or self.has_legal_representative_authorization

    @property
    def has_legal_representative_authorization(self):
        return hasattr(self, "legal_representative_authorization")

    def _forget_beneficiary_data(self):
        """Her legal representative and her showcased projects name her: they go with her."""
        if self.has_legal_representative_authorization:
            self.legal_representative_authorization.proof_pdf.delete(save=False)
            self.legal_representative_authorization.delete()
        self.makeuse_projects.all().delete()
