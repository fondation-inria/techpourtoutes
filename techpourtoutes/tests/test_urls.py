import pytest
from django.urls import get_resolver, reverse

URLCONFS = [
    "techpourtoutes.urls_common",
    "techpourtoutes.urls_program",
    "techpourtoutes.urls_coalition",
]


@pytest.mark.parametrize("urlconf", URLCONFS)
def test_routes_end_with_a_slash(urlconf):
    """A slash-less route 404s on the slash-terminated URL: APPEND_SLASH never strips one."""
    routes = [str(pattern.pattern) for pattern in get_resolver(urlconf).url_patterns]
    assert [route for route in routes if route and not route.endswith("/")] == []


@pytest.mark.django_db
def test_legacy_home_page_redirects_permanently_to_home(client):
    response = client.get("/page-d-accueil-techpourtoutes-992956", follow=True)

    assert response.redirect_chain[-1] == ("/", 301)


@pytest.mark.django_db
def test_legacy_sign_up_page_redirects_permanently_to_beneficiary_inscription_funnel(client):
    response = client.get("/pour-s-inscrire-c-est-juste-ici-532220", follow=True)

    assert (reverse("new_beneficiary_inscription_funnel"), 301) in response.redirect_chain
    assert response.redirect_chain[-1] == (reverse("beneficiary_inscription_funnel"), 302)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("legacy_path", "url_name"),
    [
        ("/techpourtoutes-c-est-quoi-596446/", "program_home"),
        ("/techpourtoutes-pour-qui-458112/", "program_home"),
        ("/les-metiers-du-numerique-300966/", "program_home"),
        ("/questions/", "program_home"),
        ("/mentions-legales-044601/", "mentions_legales"),
        ("/rejoignez-l-equipe-621403/", "notre_manifeste"),
        ("/qui-sommes-nous-008851/", "qui_sommes_nous"),
    ],
)
def test_legacy_page_redirects_permanently(client, legacy_path, url_name):
    response = client.get(legacy_path)

    assert response.status_code == 301
    assert response["Location"] == reverse(url_name)
