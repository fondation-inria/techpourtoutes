from django import forms
from django.urls import reverse_lazy
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from ..models import ManifesteSignature
from .fields import EmailField


class ManifesteSignatureForm(forms.Form):
    """Lightweight manifeste signature: collects identity + organisation, no account."""

    first_name = forms.CharField(label=_("Votre prénom*"), max_length=150)
    last_name = forms.CharField(label=_("Votre nom*"), max_length=150)
    email = EmailField(
        label=_("Votre adresse mail*"),
        max_length=254,
        error_messages={"invalid": _("Saisissez une adresse mail valide.")},
    )
    structure_name = forms.CharField(label=_("Votre organisation*"), max_length=255)
    newsletter_consent = forms.BooleanField(
        label=_("J'accepte de recevoir ponctuellement des nouvelles de TechPourToutes"),
        required=False,
    )
    data_policy_accepted = forms.BooleanField(
        error_messages={
            "required": _(
                "Vous devez accepter la politique de gestion des données personnelles pour signer."
            )
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["data_policy_accepted"].label = format_html(
            "J'accepte la "
            "<a href='{}' class='inline-link' target='_blank'>"
            "politique de gestion des données personnelles"
            "</a> de TechPourToutes.*",
            reverse_lazy("donnees_personnelles"),
        )

    def save(self):
        """An address that already signed keeps its first signature. Postgres settles it, so that
        two submissions at once cannot fail."""
        signature = ManifesteSignature(
            first_name=self.cleaned_data["first_name"],
            last_name=self.cleaned_data["last_name"],
            email=self.cleaned_data["email"],
            structure_name=self.cleaned_data["structure_name"],
        )
        ManifesteSignature.objects.bulk_create([signature], ignore_conflicts=True)
