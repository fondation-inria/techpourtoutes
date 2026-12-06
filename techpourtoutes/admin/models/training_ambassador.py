from django.contrib import admin

from techpourtoutes.models import TrainingAmbassador

from .training_experience import TrainingExperienceInline
from .user import PERSONAL_FIELDS, AccountCreationFieldsMixin


@admin.register(TrainingAmbassador)
class TrainingAmbassadorAdmin(AccountCreationFieldsMixin, admin.ModelAdmin):
    readonly_fields = ("manifesto_signed_at", "last_login", "created_at", "updated_at")
    fieldsets = (
        (
            "Infos personnelles",
            {
                "fields": (
                    *PERSONAL_FIELDS,
                    "birth_date",
                    "manifesto_signed_at",
                )
            },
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

    list_display = ("first_name", "last_name", "email", "birth_date", "created_at")
    list_display_links = list_display
    search_fields = ("first_name", "last_name", "email")
    list_filter = (("created_at", admin.DateFieldListFilter),)
    inlines = [TrainingExperienceInline]
