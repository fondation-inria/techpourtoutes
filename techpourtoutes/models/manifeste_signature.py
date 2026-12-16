from django.utils.translation import gettext_lazy as _

from .base import BaseModel


class ManifesteSignature(BaseModel):
    """One signature of the manifeste through its page, kept without anything personal."""

    class Meta:
        verbose_name = _("signature du manifeste")
        verbose_name_plural = _("signatures du manifeste")
