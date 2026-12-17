from django import forms
from django.db import models
from django.utils.formats import localize_input
from django.utils.translation import gettext_lazy as _

from ...models import Event

# Written by the autocomplete, never typed. `address`, `postal_code` and `city` are left out:
# they become visible inputs when the geocoding API is unreachable.
GEOCODED_FIELDS = ("poi_name", "cog_code", "longitude", "latitude", "ban_id")
ADDRESS_FIELDS = ("address", "postal_code", "city", *GEOCODED_FIELDS)


class Pricing(models.TextChoices):
    """Form-only: the event stores the price it amounts to, not the answer she gave."""

    FREE = "free", _("Gratuit")
    PAID = "paid", _("Payant")


# Their inputs are plain text: the browser is not the one to say what a link or a price looks
# like, so its native bubble never fires and these messages are rendered under the field instead.
URL_ERRORS = {"invalid": _("Saisissez un lien valide, par exemple www.techpourtoutes.io")}
PRICE_ERRORS = {"invalid": _("Saisissez un nombre (par exemple 20 ou 12,50)")}


class EventLocationForm(forms.Form):
    location_type = forms.ChoiceField(
        choices=Event.LocationType.choices, label=_("Où se déroule l'événement ?*")
    )
    address = forms.CharField(required=False, label=_("Quelle est l'adresse de l'événement ?*"))
    postal_code = forms.CharField(required=False, label=_("Code postal*"))
    city = forms.CharField(required=False, label=_("Ville*"))
    poi_name = forms.CharField(required=False, widget=forms.HiddenInput)
    cog_code = forms.CharField(required=False, widget=forms.HiddenInput)
    longitude = forms.FloatField(required=False, widget=forms.HiddenInput)
    latitude = forms.FloatField(required=False, widget=forms.HiddenInput)
    ban_id = forms.CharField(required=False, widget=forms.HiddenInput)
    address_api_down = forms.BooleanField(required=False, widget=forms.HiddenInput)
    online_url = forms.URLField(
        required=False,
        label=_("Quel est le lien de connexion à l'événement ?"),
        help_text=_("Lien pour rejoindre l'événement"),
        error_messages=URL_ERRORS,
    )
    access_type = forms.ChoiceField(
        choices=Event.AccessType.choices, label=_("Quelles sont les modalités d'inscription ?*")
    )
    registration_url = forms.URLField(required=False, error_messages=URL_ERRORS)
    pricing = forms.ChoiceField(choices=Pricing.choices, label=_("L'événement est-il gratuit ?*"))
    price = forms.DecimalField(
        required=False,
        max_digits=8,
        decimal_places=2,
        min_value=0,
        localize=True,
        label=_("Tarif*"),
        error_messages=PRICE_ERRORS,
    )

    def __init__(self, *args, event=None, targeted=False, **kwargs):
        if event is not None:
            kwargs.setdefault("initial", self._initial_from_event(event))
        super().__init__(*args, **kwargs)
        self.targeted = targeted

    @property
    def event_fields(self):
        """`address_api_down` says how the address was obtained and `pricing` which branch she
        answered: the event stores neither."""
        return {
            field: value
            for field, value in self.cleaned_data.items()
            if field not in ("address_api_down", "pricing")
        }

    def clean(self):
        cleaned_data = super().clean()
        self._clean_location(cleaned_data)
        self._clean_registration(cleaned_data)
        self._clean_price(cleaned_data)
        return cleaned_data

    def _clean_location(self, cleaned_data):
        """Only one of the two branches survives: she may fill an address then switch to online."""
        if cleaned_data.get("location_type") == Event.LocationType.PHYSICAL:
            cleaned_data["online_url"] = ""
            self._require_address(cleaned_data)
            return
        for field in ADDRESS_FIELDS:
            cleaned_data[field] = None if field in ("longitude", "latitude") else ""

    def _require_address(self, cleaned_data):
        """Without the autocomplete there is nothing to geocode with, so the three parts of the
        address have to be typed in full. With it, a place picked from the POI index stands in
        for the street address the API cannot give it."""
        if self.api_down:
            for field in ("address", "postal_code", "city"):
                if not cleaned_data.get(field):
                    self.add_error(field, _("Renseignez l'adresse de l'événement."))
        elif not (cleaned_data.get("address") or cleaned_data.get("poi_name")):
            self.add_error("address", _("Renseignez l'adresse ou le lieu de l'événement."))

    def _clean_registration(self, cleaned_data):
        """A link that failed to parse is dropped from `cleaned_data`, so the field looks empty
        here: `has_error` is what tells a missing link from a malformed one, which has already
        said what is wrong with it."""
        if self.targeted or cleaned_data.get("access_type") == Event.AccessType.OPEN:
            cleaned_data["registration_url"] = ""
        elif cleaned_data.get("access_type") and not (
            cleaned_data.get("registration_url") or self.has_error("registration_url")
        ):
            self.add_error("registration_url", _("Renseignez le lien d'inscription."))

    def _clean_price(self, cleaned_data):
        """A free event costs zero whatever the field was left at, and a paid one has to name
        its price — unless it already said what is wrong with the one that was typed."""
        if cleaned_data.get("pricing") == Pricing.FREE:
            cleaned_data["price"] = 0
        elif cleaned_data.get("pricing") == Pricing.PAID and not (
            cleaned_data.get("price") is not None or self.has_error("price")
        ):
            self.add_error("price", _("Renseignez le tarif de l'événement."))

    @property
    def api_down(self):
        return self.cleaned_data.get("address_api_down", False)

    def _initial_from_event(self, event):
        """`pricing` is the branch she answered rather than a column, so it is read back off
        the price. The coordinates are stringified for the same reason the dates are: a float
        rendered into a hidden input would come back with a comma."""
        return {
            "location_type": event.location_type,
            "address": event.address,
            "postal_code": event.postal_code,
            "city": event.city,
            "poi_name": event.poi_name,
            "cog_code": event.cog_code,
            "longitude": "" if event.longitude is None else repr(event.longitude),
            "latitude": "" if event.latitude is None else repr(event.latitude),
            "ban_id": event.ban_id,
            "online_url": event.online_url,
            "access_type": event.access_type,
            "registration_url": event.registration_url,
            "pricing": Pricing.FREE if not event.price else Pricing.PAID,
            "price": "" if not event.price else localize_input(event.price),
        }
