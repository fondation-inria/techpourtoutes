from django.db import models
from django.utils.translation import gettext_lazy as _

from .base import BaseModel
from .event import Event
from .user import User


class EventRegistration(BaseModel):
    """One person registered for an event reserved to her role."""

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="registrations",
        verbose_name=_("événement"),
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="event_registrations",
        verbose_name=_("inscrite"),
    )

    class Meta:
        verbose_name = _("inscription")
        verbose_name_plural = _("inscriptions")
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"],
                name="unique_event_registration_per_user",
            ),
        ]

    def __str__(self):
        return f"{self.user.full_name} – {self.event.title}"
