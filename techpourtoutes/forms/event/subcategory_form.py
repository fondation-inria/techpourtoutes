from django import forms
from django.utils.translation import gettext_lazy as _

from ...models import Event


class EventSubcategoryForm(forms.Form):
    # The blank choice is the select's placeholder: the component renders it on the trigger and
    # leaves it out of the list. Being required, the field rejects it as a value.
    subcategory = forms.ChoiceField(
        choices=[("", _("Sélectionner une option")), *Event.Subcategory.sorted_choices()],
        label=_("Quel type d'événement voulez-vous proposer ?"),
    )
    subcategory_other = forms.CharField(
        required=False, max_length=22, label=_("Veuillez préciser le type d'événement")
    )
    audience = forms.ChoiceField(
        choices=Event.Audience.choices,
        initial=Event.Audience.EVERYONE,
        label=_("À qui est destiné cet événement ?"),
    )
    target_roles = forms.MultipleChoiceField(
        choices=Event.TargetRole.choices,
        required=False,
        label=_("Qui peut y participer ?"),
    )

    def __init__(self, *args, event=None, user=None, **kwargs):
        if event is not None:
            kwargs.setdefault("initial", self._initial_from_event(event))
        super().__init__(*args, **kwargs)
        if not (user and user.is_event_moderator):
            del self.fields["audience"]
            del self.fields["target_roles"]

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("subcategory") == Event.Subcategory.OTHER and not cleaned_data.get(
            "subcategory_other"
        ):
            self.add_error("subcategory_other", _("Précisez le type d'événement."))
        self._clean_target_roles(cleaned_data)
        return cleaned_data

    @property
    def event_fields(self):
        fields = {"subcategory": self.resolved_subcategory}
        if "audience" in self.fields:
            fields |= {
                "audience": self.cleaned_data["audience"],
                "target_roles": self.cleaned_data["target_roles"],
            }
        return fields

    @property
    def target_role_groups(self):
        """The ambassadors' two statuses sit under one box that ticks both."""
        roles = Event.TargetRole
        return [
            {"label": roles.BENEFICIARY.label, "roles": [roles.BENEFICIARY]},
            {
                "label": _("Ambassadrices"),
                "roles": [roles.APPROVED_TRAINING_AMBASSADOR, roles.PENDING_TRAINING_AMBASSADOR],
            },
            {"label": roles.PRO.label, "roles": [roles.PRO]},
        ]

    def _clean_target_roles(self, cleaned_data):
        if cleaned_data.get("audience") == Event.Audience.EVERYONE:
            cleaned_data["target_roles"] = []
        elif cleaned_data.get("audience") and not cleaned_data.get("target_roles"):
            self.add_error("target_roles", _("Cochez au moins un public."))

    @property
    def resolved_subcategory(self):
        """ "Autre" is a prompt, not a value: what she typed is what the event carries."""
        if self.cleaned_data["subcategory"] == Event.Subcategory.OTHER:
            return self.cleaned_data["subcategory_other"]
        return self.cleaned_data["subcategory"]

    def _initial_from_event(self, event):
        """The mirror of `resolved_subcategory`: an unlisted subcategory is the free text
        typed under "Autre"."""
        listed = event.subcategory in Event.Subcategory.values
        return {
            "subcategory": event.subcategory if listed else Event.Subcategory.OTHER,
            "subcategory_other": "" if listed else event.subcategory,
            "audience": event.audience,
            "target_roles": event.target_roles,
        }
