from django.contrib import admin
from django.db import transaction

from techpourtoutes.models import User
from techpourtoutes.tasks import remove_discord_guild_member_task

from .training_experience import TrainingExperienceInline

PERSONAL_FIELDS = ("civility", "first_name", "last_name", "email", "phone", "postal_code")


class AccountCreationFieldsMixin:
    """Fields typed when the account is created, then locked — editing them is the funnel's job."""

    CREATE_ONLY_FIELDS = ("email", "brevo_sync_enabled")

    def get_readonly_fields(self, _request, obj=None):
        if obj is None:
            return self.readonly_fields
        return (*self.readonly_fields, *self.CREATE_ONLY_FIELDS)


class DiscordMembershipMixin:
    """Deactivating or deleting an account also removes her from the Discord server she joined,
    which the activation checkbox warns of."""

    def get_form(self, request, obj=None, change=False, **kwargs):
        form = super().get_form(request, obj, change, **kwargs)
        if obj is not None and obj.discord_user_id is not None and "is_active" in form.base_fields:
            form.base_fields[
                "is_active"
            ].help_text = "Si décoché, ce compte est désactivé et retiré du serveur Discord."
        return form

    def save_form(self, request, form, change):
        """The Discord account is the one on file, read and unlinked under the lock a link takes:
        she may have linked one since her page was loaded."""
        obj = super().save_form(request, form, change)
        if change and not obj.is_active:
            on_file = User.all_objects.select_for_update().filter(pk=obj.pk)
            discord_user_id = on_file.values_list("discord_user_id", flat=True).get()
            if discord_user_id is not None:
                _leave_discord_server(discord_user_id)
                on_file.update(discord_user_id=None)
            obj.discord_user_id = None
        return obj

    def delete_model(self, request, obj):
        if obj.discord_user_id is not None:
            _leave_discord_server(obj.discord_user_id)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        linked = queryset.exclude(discord_user_id=None)
        for discord_user_id in linked.values_list("discord_user_id", flat=True):
            _leave_discord_server(discord_user_id)
        super().delete_queryset(request, queryset)


def _leave_discord_server(discord_user_id):
    transaction.on_commit(lambda: remove_discord_guild_member_task.delay(discord_user_id))


@admin.register(User)
class UserAdmin(DiscordMembershipMixin, AccountCreationFieldsMixin, admin.ModelAdmin):
    readonly_fields = (
        "last_login",
        "created_at",
        "updated_at",
        "jobirl_user_id",
        "faveod_id",
    )
    fieldsets = (
        (
            "Infos personnelles",
            {"fields": (*PERSONAL_FIELDS, "username")},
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
    )

    list_display = ("first_name", "last_name", "email", "created_at")
    list_display_links = list_display
    search_fields = ("first_name", "last_name", "email")
    list_filter = (("created_at", admin.DateFieldListFilter),)
    inlines = [TrainingExperienceInline]
