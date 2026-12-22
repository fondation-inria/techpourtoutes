from functools import partial

import sentry_sdk
from django.conf import settings
from django.db import DatabaseError
from django.http import HttpResponsePermanentRedirect
from django.urls import Resolver404, resolve, reverse


def coalition_host_redirect(get_response):
    """Send the coalition vanity subdomain to the coalition pages of the main site."""

    def middleware(request):
        if request.get_host() != settings.COALITION_OLD_HOST:
            return get_response(request)
        return HttpResponsePermanentRedirect(f"{settings.SITE_URL}{_coalition_path(request)}")

    return middleware


def _coalition_path(request):
    path = f"/coalition{request.path}"
    try:
        resolve(path)
    except Resolver404:
        return reverse("coalition_home")
    return f"{path}?{request.GET.urlencode()}" if request.GET else path


ROLES = ("pro", "beneficiary", "training_ambassador")


def sentry_context(get_response):
    """Tells Sentry which account hit an error, by its pk and its roles, never by her email or
    her name. The account is only read when an error is sent, so that no request pays for it.

    Without Sentry, nothing gives each request a scope of its own, where the processor would pile
    up forever."""

    def middleware(request):
        if sentry_sdk.get_client().is_active():
            sentry_sdk.get_isolation_scope().add_event_processor(
                partial(_describe_account, request)
            )
        return get_response(request)

    return middleware


def _describe_account(request, event, hint):
    try:
        roles = _roles(request.user)
    except DatabaseError:
        # Sentry drops an event whose processor raises: the database failing must not hide the
        # error it caused.
        return event
    if request.user.is_authenticated:
        event["user"] = {"id": str(request.user.pk)}
    event.setdefault("tags", {})["roles"] = roles
    return event


def _roles(user):
    if not user.is_authenticated:
        return "anonymous"
    return ",".join(role for role in ROLES if getattr(user, f"is_{role}")) or "none"
