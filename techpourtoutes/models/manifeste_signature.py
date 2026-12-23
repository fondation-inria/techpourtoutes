from django.db import models
from django.utils.translation import gettext_lazy as _

from .base import BaseModel


class ManifesteSignature(BaseModel):
    """One signature of the manifeste through its page, by someone who needs no account."""

    first_name = models.CharField(max_length=150, verbose_name=_("prénom"))
    last_name = models.CharField(max_length=150, verbose_name=_("nom"))
    email = models.EmailField(unique=True, verbose_name=_("adresse mail"))
    structure_name = models.CharField(max_length=255, verbose_name=_("organisation"))

    class Meta:
        verbose_name = _("signature du manifeste")
        verbose_name_plural = _("signatures du manifeste")

    def clean(self):
        """Lowercased before the address is checked against those that already signed."""
        self.email = self.email.lower()

    def __str__(self):
        return f"{self.first_name} {self.last_name} – {self.structure_name}"
