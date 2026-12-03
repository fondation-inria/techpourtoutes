from django.db import models
from django.utils.translation import gettext_lazy as _

from .base import BaseModel
from .user import User


class ActiveProfileManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().select_related("user").filter(user__is_active=True)


class Profile(BaseModel):
    """A role taken on by a `User`: the account holds who she is, the profile what the role adds.

    Saving, reloading, deleting or soft-deleting a profile does the same to its account, so that
    a profile can be handled on its own, as the role it stands for."""

    id = None
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="%(class)s",
        verbose_name=_("compte"),
    )

    objects = ActiveProfileManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def __str__(self):
        return str(self.user)

    def save(self, *args, **kwargs):
        if self._state.adding and not self.user.password:
            self.user.set_unusable_password()
        self.user.save()
        super().save(*args, **kwargs)

    def refresh_from_db(self, using=None, fields=None, from_queryset=None):
        super().refresh_from_db(using=using, fields=fields, from_queryset=from_queryset)
        if fields is None:
            self.user.refresh_from_db(using=using)

    def delete(self, *args, **kwargs):
        return self.user.delete(*args, **kwargs)

    def soft_delete(self):
        self.user.soft_delete()
        self.save()
