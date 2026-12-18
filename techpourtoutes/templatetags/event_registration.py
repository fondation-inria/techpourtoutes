from django import template

from ..models import Event

register = template.Library()


@register.filter
def is_open_to(event, user):
    return event.is_open_to(user)


@register.simple_tag(takes_context=True)
def registered_event_title(context):
    """The event she registered for on her way in: told once, in the welcome modal."""
    return context["request"].session.pop("registered_event_title", "")


@register.simple_tag(takes_context=True)
def confirmed_event_registration(context):
    """The event she logged in to register for: confirmed once, on the page she lands on."""
    event_pk = context["request"].session.pop("registered_event", None)
    return Event.objects.filter(pk=event_pk).first() if event_pk else None
