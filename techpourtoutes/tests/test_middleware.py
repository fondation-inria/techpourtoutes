from unittest.mock import patch

import pytest
from django.urls import reverse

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

    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        client.get(reverse("program_home"))

    sentry_sdk.set_user.assert_called_once_with({"id": str(beneficiary.pk)})
    sentry_sdk.set_tag.assert_called_once_with("roles", "beneficiary")


@pytest.mark.django_db
def test_sentry_context_gives_every_role_of_the_account(client, beneficiary):
    beneficiary.is_training_ambassador = True
    beneficiary.save()
    client.force_login(beneficiary)

    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        client.get(reverse("program_home"))

    sentry_sdk.set_tag.assert_called_once_with("roles", "beneficiary,training_ambassador")


@pytest.mark.django_db
def test_sentry_context_tells_an_account_without_role(client, beneficiary):
    beneficiary.is_beneficiary = False
    beneficiary.save()
    client.force_login(beneficiary)

    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        client.get(reverse("program_home"))

    sentry_sdk.set_tag.assert_called_once_with("roles", "none")


@pytest.mark.django_db
def test_sentry_context_tells_an_anonymous_visitor(client):
    with patch("techpourtoutes.middleware.sentry_sdk") as sentry_sdk:
        client.get(reverse("program_home"))

    sentry_sdk.set_user.assert_not_called()
    sentry_sdk.set_tag.assert_called_once_with("roles", "anonymous")
