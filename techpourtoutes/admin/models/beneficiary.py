from django.contrib import admin

from techpourtoutes.models import Beneficiary

from ..filters import MentoringStatusFilter
from .clicked_job_posting import BeneficiaryClickedJobPostingInline
from .legal_representative_authorization import LegalRepresentativeAuthorizationInline
from .profile import ProfileAdmin
from .saved_event import BeneficiarySavedEventInline
from .saved_job_posting import BeneficiarySavedJobPostingInline
from .user import PERSONAL_FIELDS


@admin.register(Beneficiary)
class BeneficiaryAdmin(ProfileAdmin):
    readonly_fields = (
        "last_login",
        "created_at",
        "updated_at",
        "jobirl_user_id",
    )
    fieldsets = (
        (
            "Infos personnelles",
            {"fields": (*PERSONAL_FIELDS, "birth_date")},
        ),
        (
            "Mentorat",
            {"fields": ("jobirl_user_id",)},
        ),
        (
            "Autres infos",
            {
                "fields": (
                    "last_login",
                    "created_at",
                    "updated_at",
                    "brevo_sync_enabled",
                    "is_active",
                )
            },
        ),
    )

    list_display = (
        "user__first_name",
        "user__last_name",
        "user__email",
        "birth_date",
        "created_at",
    )
    list_display_links = list_display
    search_fields = ("user__first_name", "user__last_name", "user__email")
    list_filter = (MentoringStatusFilter, ("created_at", admin.DateFieldListFilter))
    inlines = [
        BeneficiarySavedEventInline,
        BeneficiarySavedJobPostingInline,
        BeneficiaryClickedJobPostingInline,
        LegalRepresentativeAuthorizationInline,
    ]
