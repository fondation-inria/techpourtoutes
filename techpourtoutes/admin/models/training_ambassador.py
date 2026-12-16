from django.contrib import admin, messages
from django.contrib.admin.utils import flatten_fieldsets, unquote
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import path, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from techpourtoutes.models import TrainingAmbassador, User
from techpourtoutes.services.training_ambassador.moderate_training_ambassador import (
    DONE,
    ModerateTrainingAmbassador,
)
from techpourtoutes.utils.structure_type_teams import moderates_training_ambassadors

from .training_experience import TrainingExperienceInline
from .user import PERSONAL_FIELDS, AccountCreationFieldsMixin, DiscordMembershipMixin

DECISION_FIELD = "training_ambassador_status"

Status = TrainingAmbassador.TrainingAmbassadorStatus

# The submit buttons of the change form, the status each sets and its label. The team decides a
# pending request; a superuser sets any status, whatever the current one.
_BUTTONS = {
    "_set_pending": (Status.PENDING, "Remettre en attente"),
    "_approve": (Status.APPROVED, "Valider"),
    "_reject": (Status.REJECTED, "Refuser"),
}
# The decisions offered on the list, as they appear in the URL.
_LIST_DECISIONS = {"approve": Status.APPROVED, "reject": Status.REJECTED}


def _status_from(data):
    return next((status for name, (status, _label) in _BUTTONS.items() if name in data), None)


@admin.register(TrainingAmbassador)
class TrainingAmbassadorAdmin(
    DiscordMembershipMixin, AccountCreationFieldsMixin, admin.ModelAdmin
):
    readonly_fields = (
        "manifesto_signed_at",
        DECISION_FIELD,
        "discord_terms_accepted_at",
        "last_login",
        "created_at",
        "updated_at",
    )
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
        ("Ambassadorat étudiant", {"fields": (DECISION_FIELD, "discord_terms_accepted_at")}),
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
        "first_name",
        "last_name",
        "email",
        "birth_date",
        DECISION_FIELD,
        "created_at",
        "list_decision",
    )
    list_display_links = list_display[:-1]
    search_fields = ("first_name", "last_name", "email")
    list_filter = (DECISION_FIELD, ("created_at", admin.DateFieldListFilter))
    inlines = [TrainingExperienceInline]

    def get_fieldsets(self, request, obj=None):
        """An account created here asks nothing yet: her request awaits a decision once made."""
        fieldsets = super().get_fieldsets(request, obj)
        if obj is None:
            return tuple(
                (title, options)
                for title, options in fieldsets
                if title != "Ambassadorat étudiant"
            )
        return fieldsets

    def get_readonly_fields(self, request, obj=None):
        """Her status is only ever set by the buttons; the team edits nothing else either."""
        readonly_fields = super().get_readonly_fields(request, obj)
        if request.user.is_superuser:
            return readonly_fields
        return tuple(dict.fromkeys((*readonly_fields, *flatten_fieldsets(self.fieldsets))))

    def has_view_permission(self, request, obj=None):
        return super().has_view_permission(request, obj) and _decides(request.user)

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and _decides(request.user)

    # ------------------- from her page -------------------

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        """The buttons under her section, the one of her current status disabled."""
        if change:
            context["decision_buttons"] = [
                {
                    "name": name,
                    "label": label,
                    "enabled": _may_set(request.user, obj, status),
                    "confirmation": _confirmation(obj, status, label),
                }
                for name, (status, label) in _BUTTONS.items()
                if request.user.is_superuser or _may_set(request.user, obj, status)
            ]
        return super().render_change_form(request, context, add, change, form_url, obj)

    def save_model(self, request, obj, form, change):
        """A decision saves her account with whatever else was edited, then tells her. One she
        may not take — a status already set, a request already decided, even meanwhile — only
        saves, keeping the status on file."""
        status = _status_from(request.POST)
        if status and _may_set(request.user, obj, status):
            result = ModerateTrainingAmbassador(training_ambassador=obj, status=status)
            if result.success:
                obj._decided = True
                return
            self.message_user(request, result.errors[0], messages.ERROR)
        if change:
            self._save_keeping_what_the_form_does_not_edit(request, obj, form, change)
        else:
            super().save_model(request, obj, form, change)

    def response_change(self, request, obj):
        """A decision is not just any change: say which it was."""
        if getattr(obj, "_decided", False):
            self._tell_the_decision(request, obj)
            return self.response_post_save_change(request, obj)
        return super().response_change(request, obj)

    # ------------------- from the list -------------------

    @admin.display(description=_("décision"))
    def list_decision(self, obj):
        """Valider and Refuser on a pending request: they post to `decide`, from within the list's
        own form, which carries the CSRF token."""
        if obj.training_ambassador_status != Status.PENDING:
            return ""
        return render_to_string(
            "admin/techpourtoutes/trainingambassador/list_decision.html",
            {
                "approve_url": self._decide_url(obj, "approve"),
                "reject_url": self._decide_url(obj, "reject"),
            },
        )

    def get_urls(self):
        return [
            path(
                "<path:object_id>/decider/<str:decision>/",
                self.admin_site.admin_view(require_POST(self.decide)),
                name="techpourtoutes_trainingambassador_decide",
            ),
            *super().get_urls(),
        ]

    def decide(self, request, object_id, decision):
        """A pending request decided from the list, which she is brought back to."""
        obj = self.get_object(request, unquote(object_id))
        status = _LIST_DECISIONS.get(decision)
        if obj is None or status is None:
            raise Http404
        if not self.has_change_permission(request, obj):
            raise PermissionDenied
        if obj.training_ambassador_status == Status.PENDING:
            result = ModerateTrainingAmbassador(training_ambassador=obj, status=status)
            if result.success:
                self._tell_the_decision(request, obj)
            else:
                self.message_user(request, result.errors[0], messages.ERROR)
        return redirect(self._back_to_the_list(request))

    # ------------------- private -------------------

    def _save_keeping_what_the_form_does_not_edit(self, request, obj, form, change):
        """Her status and her Discord account are read under the lock a decision or a link takes:
        either may have changed since she was loaded, and a save writes every column."""
        with transaction.atomic():
            obj.training_ambassador_status, obj.discord_user_id = (
                User.all_objects.select_for_update()
                .values_list(DECISION_FIELD, "discord_user_id")
                .get(pk=obj.pk)
            )
            super().save_model(request, obj, form, change)

    def _tell_the_decision(self, request, obj):
        self.message_user(
            request,
            f"La demande de {obj.full_name} a été {DONE[obj.training_ambassador_status]}.",
        )

    def _decide_url(self, obj, decision):
        return reverse("admin:techpourtoutes_trainingambassador_decide", args=[obj.pk, decision])

    def _back_to_the_list(self, request):
        """The list as she left it, filters included."""
        referer = request.headers.get("referer", "")
        if url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
            return referer
        return reverse("admin:techpourtoutes_trainingambassador_changelist")


def _decides(user):
    """Among the Chargées de mission, only the team following the training ambassadors."""
    return user.is_superuser or moderates_training_ambassadors(user.email)


def _may_set(user, ambassador, status):
    """A superuser sets any other status; the team only decides a pending request."""
    current = ambassador.training_ambassador_status
    if status == current:
        return False
    return user.is_superuser or (current == Status.PENDING and status != Status.PENDING)


def _confirmation(ambassador, status, label):
    """What the team confirms, warned when her decision also removes her from Discord."""
    if (
        ambassador.is_approved_training_ambassador
        and status != Status.APPROVED
        and ambassador.discord_user_id is not None
    ):
        return f"{label} : elle sera aussi retirée du serveur Discord. Confirmer ?"
    return f"{label} : confirmer ?"
