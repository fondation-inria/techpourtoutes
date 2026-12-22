from unittest.mock import Mock, patch

import pytest
from django.contrib.auth.models import AnonymousUser
from django.db import OperationalError
from django.http import HttpResponse
from django.urls import reverse
from django.utils.functional import SimpleLazyObject

from techpourtoutes.middleware import sentry_context

COALITION_OLD_HOST = "coalition.techpourtoutes.io"


@pytest.fixture(autouse=True)
def coalition_host(settings):
    settings.ALLOWED_HOSTS = ["testserver", COALITION_OLD_HOST]
    settings.COALITION_OLD_HOST = COALITION_OLD_HOST
    settings.SITE_URL = "https://techpourtoutes.io"


def test_coalition_host_redirects_root_to_coalition_home(client):
    response = client.get("/", HTTP_HOST=COALITION_OLD_HOST)

    assert response.status_code == 301
    assert response["Location"] == "https://techpourtoutes.io/coalition/"


def test_coalition_host_keeps_the_path_and_query_string(client):
    response = client.get("/mentorer/?utm_source=flyer", HTTP_HOST=COALITION_OLD_HOST)

    assert response.status_code == 301
    assert response["Location"] == "https://techpourtoutes.io/coalition/mentorer/?utm_source=flyer"


def test_coalition_host_redirects_unknown_path_to_coalition_home(client):
    response = client.get("/n-existe-pas/", HTTP_HOST=COALITION_OLD_HOST)

    assert response.status_code == 301
    assert response["Location"] == "https://techpourtoutes.io/coalition/"


@pytest.mark.django_db
def test_other_hosts_are_not_redirected(client):
    response = client.get("/mentorer/")

    assert response.status_code == 404


@pytest.mark.django_db
def test_sentry_context_gives_the_pk_and_roles_of_the_account_but_not_who_she_is(
    client, beneficiary
):
    client.force_login(beneficiary)

    assert _event_sent_after(client) == {
        "user": {"id": str(beneficiary.pk)},
        "tags": {"roles": "beneficiary"},
    }


@pytest.mark.django_db
def test_sentry_context_gives_every_role_of_the_account(client, beneficiary):
    beneficiary.is_training_ambassador = True
    beneficiary.save()
    client.force_login(beneficiary)

    assert _event_sent_after(client)["tags"] == {"roles": "beneficiary,training_ambassador"}


@pytest.mark.django_db
def test_sentry_context_tells_an_account_without_role(client, beneficiary):
    beneficiary.is_beneficiary = False
    beneficiary.save()
    client.force_login(beneficiary)

    assert _event_sent_after(client)["tags"] == {"roles": "none"}


@pytest.mark.django_db
def test_sentry_context_tells_an_anonymous_visitor(client):
    assert _event_sent_after(client) == {"tags": {"roles": "anonymous"}}


def test_sentry_context_only_loads_the_account_when_an_event_is_sent(rf):
    request = rf.get("/")
    load_user = Mock(return_value=AnonymousUser())
    request.user = SimpleLazyObject(load_user)

    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        sentry_context(lambda request: HttpResponse())(request)
    load_user.assert_not_called()

    _event_processor(sentry_sdk)({}, {})
    load_user.assert_called_once()


def test_sentry_context_keeps_the_event_when_the_account_cannot_be_loaded(rf):
    request = rf.get("/")
    request.user = SimpleLazyObject(Mock(side_effect=OperationalError("database is down")))

    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        sentry_context(lambda request: HttpResponse())(request)

    assert _event_processor(sentry_sdk)({"message": "boom"}, {}) == {"message": "boom"}


def test_sentry_context_does_nothing_without_sentry(rf):
    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        sentry_sdk.get_client.return_value.is_active.return_value = False
        sentry_context(lambda request: HttpResponse())(rf.get("/"))

    sentry_sdk.get_isolation_scope.assert_not_called()


def _event_sent_after(client):
    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        client.get(reverse("program_home"))
    return _event_processor(sentry_sdk)({}, {})


def _event_processor(sentry_sdk):
    (processor,) = sentry_sdk.get_isolation_scope.return_value.add_event_processor.call_args.args
    return processor
