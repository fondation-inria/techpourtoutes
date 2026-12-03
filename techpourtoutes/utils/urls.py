from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils.http import url_has_allowed_host_and_scheme


def safe_url(request, candidate):
    """`candidate` when it stays on this site, so that following it is no open redirect;
    an empty string otherwise."""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return ""


def valid_url(candidate):
    """`candidate` when it is a URL a link can point to; an empty string otherwise. Data from
    partners holds the odd broken link, and what it was attached to is still worth keeping."""
    try:
        URLValidator()(candidate)
    except ValidationError:
        return ""
    return candidate
