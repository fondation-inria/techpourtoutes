from urllib.parse import urlsplit

from django.urls import Resolver404, resolve


def mask_url_token(event, hint):
    """Sentry filters the query string but not the path, where our links carry the token that
    logs a user in or signs for a minor (`/se-connecter/token/<token>/`)."""
    request = event.get("request", {})
    if token := _token_in(request.get("url", "")):
        request["url"] = request["url"].replace(token, "[Filtered]")
    return event


def _token_in(url):
    try:
        return resolve(urlsplit(url).path).kwargs.get("token")
    except Resolver404:
        return None
