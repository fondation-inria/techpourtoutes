from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from techpourtoutes.models import EventRegistration

from ..read_only import ReadOnlyTabularInline


class EventRegistrationInline(ReadOnlyTabularInline):
    """On an event: who registered for it. Shown to whoever may open the event, the Chargée de
    mission included, whose group holds no permission on registrations."""

    model = EventRegistration
    fields = ("name", "email", "roles", "created_at")
    readonly_fields = fields

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user", "event")

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("techpourtoutes.view_event")

    @admin.display(description=_("nom"))
    def name(self, obj):
        return obj.user.full_name

    @admin.display(description=_("email"))
    def email(self, obj):
        return obj.user.email

    @admin.display(description=_("rôle"))
    def roles(self, obj):
        return ", ".join(str(role.label) for role in obj.event.target_roles_held_by(obj.user))
