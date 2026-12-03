from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from techpourtoutes.models import User

from .user import PERSONAL_FIELDS, AccountCreationFieldsMixin

ACCOUNT_FIELDS = (*PERSONAL_FIELDS, "brevo_sync_enabled", "is_active")


def account_formfield(name, **kwargs):
    return User._meta.get_field(name).formfield(**kwargs)


def _account_label(name):
    return User._meta.get_field(name).verbose_name


class ProfileAdminForm(forms.ModelForm):
    """Edits her account along with the profile: the account's fields, declared here, are read
    from and written to `instance.user` — created along with the profile when it is added."""

    civility = account_formfield("civility")
    first_name = account_formfield("first_name")
    last_name = account_formfield("last_name")
    email = account_formfield("email")
    phone = account_formfield("phone")
    postal_code = account_formfield("postal_code")
    brevo_sync_enabled = account_formfield("brevo_sync_enabled")
    is_active = account_formfield("is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.account = self.instance.user if self.instance.user_id else User()
        for name in self._account_fields():
            self.initial.setdefault(name, getattr(self.account, name))

    def _post_clean(self):
        super()._post_clean()
        names = [name for name in self._account_fields() if name in self.cleaned_data]
        for name in names:
            setattr(self.account, name, self.cleaned_data[name])
        try:
            self.account.full_clean(
                exclude=[field.name for field in User._meta.fields if field.name not in names]
            )
        except ValidationError as error:
            self._update_errors(error)
        self.instance.user = self.account

    def _account_fields(self):
        """Those left on the form: the admin removes the ones it shows read-only."""
        return [name for name in ACCOUNT_FIELDS if name in self.fields]


class ProfileAdmin(AccountCreationFieldsMixin, admin.ModelAdmin):
    """The admin of a role, showing and editing her account along with it — her parcours, which
    belongs to the account, listed under her fields as an inline would be."""

    form = ProfileAdminForm
    change_form_template = "admin/techpourtoutes/profile/change_form.html"

    def change_view(self, request, object_id, form_url="", extra_context=None):
        profile = self.get_object(request, object_id)
        experiences = (
            profile.user.training_experiences.select_related("school", "formation")
            if profile
            else []
        )
        extra_context = {**(extra_context or {}), "training_experiences": experiences}
        return super().change_view(request, object_id, form_url, extra_context)

    def delete_queryset(self, request, queryset):
        User.all_objects.filter(pk__in=queryset.values("pk")).delete()

    @admin.display(description=_account_label("email"))
    def email(self, obj):
        return obj.user.email

    @admin.display(description=_account_label("brevo_sync_enabled"), boolean=True)
    def brevo_sync_enabled(self, obj):
        return obj.user.brevo_sync_enabled

    @admin.display(description=_account_label("last_login"))
    def last_login(self, obj):
        return obj.user.last_login

    @admin.display(description=_account_label("jobirl_user_id"))
    def jobirl_user_id(self, obj):
        return obj.user.jobirl_user_id

    @admin.display(description=_account_label("faveod_id"))
    def faveod_id(self, obj):
        return obj.user.faveod_id
