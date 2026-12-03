from django import forms
from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from techpourtoutes.models import Pro

from ..filters import EngagementFilter
from ..stats import pro_stats
from .profile import ProfileAdmin, ProfileAdminForm, account_formfield
from .user import PERSONAL_FIELDS
from .workshop_request import WorkshopRequestInline


class ProAdminForm(ProfileAdminForm):
    """A role is ticked, not picked from a list: checkboxes read as selected on their own."""

    groups = account_formfield("groups", widget=forms.CheckboxSelectMultiple)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.user_id:
            self.initial.setdefault("groups", list(self.account.groups.all()))

    def _save_m2m(self):
        super()._save_m2m()
        self.account.groups.set(self.cleaned_data["groups"])


@admin.register(Pro)
class ProAdmin(ProfileAdmin):
    form = ProAdminForm
    readonly_fields = (
        "last_login",
        "created_at",
        "updated_at",
        "jobirl_user_id",
        "faveod_id",
        "display_engagements",
    )
    fieldsets = (
        (
            "Infos personnelles",
            {
                "fields": (
                    *PERSONAL_FIELDS,
                    "structure_type",
                    "structure_name",
                    "job_title",
                    "display_engagements",
                )
            },
        ),
        (
            "Autres infos",
            {
                "fields": (
                    "jobirl_user_id",
                    "faveod_id",
                    "last_login",
                    "created_at",
                    "updated_at",
                    "brevo_sync_enabled",
                    "is_active",
                )
            },
        ),
        (
            "Accès à l'administration",
            {
                "fields": ("groups",),
                "description": (
                    "Un rôle ouvre l'accès à l'administration, limité à ce qu'il porte. "
                    "Sans aucun rôle, le compte n'y a pas accès."
                ),
            },
        ),
    )

    list_display = (
        "user__first_name",
        "user__last_name",
        "user__email",
        "display_engagements",
        "created_at",
    )
    list_display_links = list_display
    search_fields = ("user__first_name", "user__last_name", "user__email")
    list_filter = (EngagementFilter, ("created_at", admin.DateFieldListFilter))
    inlines = [WorkshopRequestInline]

    @admin.display(description=_("engagements"))
    def display_engagements(self, obj):
        labels = dict(Pro.Engagement.choices)
        return ", ".join(str(labels[engagement]) for engagement in obj.engagements) or "—"

    def changelist_view(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), "stats": pro_stats()}
        return super().changelist_view(request, extra_context=extra_context)
