import re
from unittest.mock import patch

import pytest
from django.test import override_settings
from django.urls import reverse

from techpourtoutes.models import Level, ManifesteSignature, TrainingExperience, User
from techpourtoutes.templatetags.pro_engagements import REFUSAL_REASON
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
)


@pytest.mark.django_db
@pytest.mark.parametrize("home, cards", [("program_home", 4), ("coalition_home", 6)])
def test_the_homes_list_their_cards(client, home, cards):
    content = client.get(reverse(home)).content.decode()

    list_of_cards = r'<ul class="grid[^>]*md:grid-cols-2[^>]*>(.*?)</ul>'
    card_list = re.search(list_of_cards, content, re.DOTALL)[1]
    assert card_list.count("<li") == card_list.count("<h2") == cards


@pytest.mark.django_db
def test_coalition_home_lists_its_figures(client):
    content = client.get(reverse("coalition_home")).content.decode()

    figures = re.findall(r"<li[^>]*>\s*<p[^>]*>([^<]+)</p>", content)
    assert figures == ["17 %", "50 %", "01", "02", "03"]


@pytest.mark.django_db
def test_new_mentor_get(client):
    assert client.get(reverse("new_mentor")).status_code == 200


@pytest.mark.django_db
def test_new_internship_get(client):
    response = client.get(reverse("new_internship"))

    assert response.status_code == 200
    assert response.templates[0].name == "coalition/new_internship.html"


@pytest.mark.django_db
def test_new_work_ambassador_get(client):
    assert client.get(reverse("new_work_ambassador")).status_code == 200


@pytest.mark.django_db
def test_new_training_ambassador_get(client):
    assert client.get(reverse("new_training_ambassador")).status_code == 200


@pytest.mark.django_db
def test_new_training_ambassador_sends_a_visitor_to_her_funnel(client):
    response = client.get(reverse("new_training_ambassador"))

    assert response.context["cta_href"] == reverse("new_training_ambassador_inscription_funnel")
    assert "Je deviens ambassadrice" in response.content.decode()


@pytest.mark.django_db
def test_new_training_ambassador_sends_a_student_of_a_partner_school_to_her_screen(
    client, beneficiary, higher_ed_school
):
    TrainingExperience.objects.create(
        user=beneficiary,
        school=higher_ed_school,
        out_of_scope_formation_name="Licence informatique",
        level=Level.BAC_3,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )
    client.force_login(beneficiary)

    response = client.get(reverse("new_training_ambassador"))

    assert response.context["cta_href"] == reverse("new_training_ambassador_role")


@pytest.fixture
def beneficiary_training_ambassador(beneficiary):
    beneficiary.is_training_ambassador = True
    beneficiary.training_ambassador_status = beneficiary.TrainingAmbassadorStatus.APPROVED
    beneficiary.save()
    return beneficiary


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("user", "reason"),
    [
        (
            "pro",
            "L&#x27;ambassadorat étudiant est réservé aux étudiantes. Vous êtes inscrite sur "
            "TechPourToutes en tant que professionnelle.",
        ),
        ("training_ambassador", "Vous êtes déjà ambassadrice étudiante."),
        ("beneficiary_training_ambassador", "Tu es déjà ambassadrice étudiante."),
        (
            "beneficiary",
            "L&#x27;ambassadorat étudiant est réservé aux étudiantes du supérieur d&#x27;un "
            "établissement partenaire.",
        ),
    ],
)
def test_new_training_ambassador_shows_anyone_else_the_button_disabled_with_why(
    client, request, user, reason
):
    client.force_login(request.getfixturevalue(user))

    response = client.get(reverse("new_training_ambassador"))

    content = response.content.decode()
    assert response.context["cta_href"] is None
    assert 'aria-disabled="true"' in content
    assert reason in content
    assert reverse("new_training_ambassador_inscription_funnel") not in content


@pytest.mark.django_db
def test_new_workshop_request_get(client):
    response = client.get(reverse("new_workshop_request"))

    assert response.status_code == 200
    content = response.content.decode()
    images = re.findall(r"<img[^>]*static/images/(?:atelier|chiche|carte)[^>]*>", content)
    assert len(images) == 6
    assert all('alt=""' in image for image in images)
    assert re.search(r"<li[^>]*>\s*<div[^>]*>\s*<div[^>]*>\s*Ponctuel", content)
    assert re.search(r"<h3[^>]*>Future of Tech</h3>", content)
    assert 'menée par<span class="sr-only"> (ateliers Latitudes)</span>' in content
    assert 'menée par<span class="sr-only"> (programme Chiche)</span>' in content


@pytest.mark.django_db
def test_new_workshop_request_gives_the_size_of_each_file_to_download(client):
    content = client.get(reverse("new_workshop_request")).content.decode()

    links = re.findall(r'href="[^"]*/downloads/([^"]+)".*?\(PDF, ([^)]+)\)', content, re.DOTALL)
    assert links == [
        ("carte-emancipation-chut-tpt-261019.pdf", "25,5&nbsp;Mo"),
        ("fiche-pedago-emancipation-tpt-v3.pdf", "400&nbsp;Ko"),
    ]


@pytest.mark.django_db
def test_new_structure_engagement_get(client):
    response = client.get(reverse("new_structure_engagement"))

    assert response.status_code == 200
    logos = re.findall(
        r"<li>.*?<img[^>]*static/images/logo-[^>]*>", response.content.decode(), re.DOTALL
    )
    assert len(logos) == 3
    assert all('alt=""' in logo for logo in logos)


@pytest.mark.django_db
def test_sponsor_page_redirects_permanently_to_new_structure_engagement(client):
    response = client.get("/coalition/devenir-mecene/")

    assert response.status_code == 301
    assert response["Location"] == reverse("new_structure_engagement")


@pytest.mark.django_db
@pytest.mark.parametrize("page", ["new_internship", "new_structure_engagement"])
def test_pages_send_anonymous_visitor_to_inscription_funnel_before_events(client, page):
    html = client.get(reverse(page)).content.decode()

    assert f'href="{reverse("new_pro_inscription_funnel")}?engagement=events"' in html
    assert f'href="{reverse("new_event")}"' not in html


@pytest.mark.django_db
@pytest.mark.parametrize("page", ["new_internship", "new_structure_engagement"])
def test_pages_send_signed_in_pro_to_new_event(client, pro, page):
    client.force_login(pro)

    html = client.get(reverse(page)).content.decode()

    assert f'href="{reverse("new_event")}"' in html
    assert f"?next={reverse('index_pro_events')}" not in html


@pytest.mark.django_db
@pytest.mark.parametrize("page", ["new_internship", "new_structure_engagement"])
def test_pages_show_beneficiary_events_disabled_with_its_reason(client, beneficiary, page):
    client.force_login(beneficiary)

    html = client.get(reverse(page)).content.decode()

    assert str(REFUSAL_REASON) in html
    assert f'href="{reverse("new_event")}"' not in html
    assert f'href="{reverse("new_pro_inscription_funnel")}?engagement=events"' not in html


@pytest.mark.django_db
def test_new_internship_shows_beneficiary_internships_disabled(client, beneficiary):
    client.force_login(beneficiary)

    html = client.get(reverse("new_internship")).content.decode()

    assert "stages.techpourtoutes.io" not in html
    assert "Proposer un stage" in html


_ENGAGEMENT_PAGES = [
    ("new_mentor", "mentor"),
    ("new_work_ambassador", "work_ambassador"),
    ("new_workshop_request", "workshops"),
    ("new_structure_engagement", "sponsor"),
    ("new_structure_engagement", "mobilize_structure"),
]
_ENGAGEMENT_PAGES_OPEN_TO_SIGNED_IN = [
    (page, engagement)
    for page, engagement in _ENGAGEMENT_PAGES
    if engagement != "mobilize_structure"
]


@pytest.mark.django_db
@pytest.mark.parametrize(("page", "engagement"), _ENGAGEMENT_PAGES)
def test_engagement_pages_send_anonymous_visitor_to_inscription_funnel(client, page, engagement):
    html = client.get(reverse(page)).content.decode()
    engagement_url = reverse("new_pro_engagement", args=[engagement])
    assert f'href="{engagement_url}"' in html

    response = client.get(engagement_url)

    assert response["Location"] == (
        f"{reverse('new_pro_inscription_funnel')}?engagement={engagement}"
    )


@pytest.mark.django_db
@pytest.mark.parametrize(("page", "engagement"), _ENGAGEMENT_PAGES_OPEN_TO_SIGNED_IN)
def test_engagement_pages_link_pro_with_a_screen_left_to_new_pro_engagement(
    client, pro, page, engagement
):
    client.force_login(pro)

    html = client.get(reverse(page)).content.decode()

    assert f'href="{reverse("new_pro_engagement", args=[engagement])}"' in html


@pytest.mark.django_db
def test_new_mentor_lets_pro_with_nothing_left_to_give_add_the_engagement_at_once(client, pro):
    pro.structure_type = "company"
    pro.save()
    client.force_login(pro)

    html = client.get(reverse("new_mentor")).content.decode()

    add_url = reverse("create_pro_engagement", args=["mentor"])
    assert f'hx-post="{add_url}?next={reverse("new_mentor")}"' in html
    assert f'href="{reverse("new_pro_engagement", args=["mentor"])}"' not in html


@pytest.mark.django_db
@pytest.mark.parametrize("engagements", [[], ["sponsor"]])
def test_new_structure_engagement_always_links_pro_to_the_sponsor_screen(client, pro, engagements):
    pro.structure_type = "company"
    pro.engagements = engagements
    pro.save()
    client.force_login(pro)

    html = client.get(reverse("new_structure_engagement")).content.decode()

    assert f'href="{reverse("new_pro_engagement", args=["sponsor"])}"' in html
    assert reverse("create_pro_engagement", args=["sponsor"]) not in html


@pytest.mark.django_db
def test_new_mentor_sends_mentor_to_her_mentoring_space(client, pro):
    pro.engagements = ["mentor"]
    pro.save()
    client.force_login(pro)

    html = client.get(reverse("new_mentor")).content.decode()

    assert f'href="{reverse("login_to_jobirl")}"' in html
    assert "Rejoindre mon espace mentorat" in html
    assert reverse("new_pro_engagement", args=["mentor"]) not in html


@pytest.mark.django_db
@pytest.mark.parametrize(("page", "engagement"), _ENGAGEMENT_PAGES_OPEN_TO_SIGNED_IN)
def test_engagement_pages_show_beneficiary_the_engagement_disabled_with_its_reason(
    client, beneficiary, page, engagement
):
    client.force_login(beneficiary)

    html = client.get(reverse(page)).content.decode()

    assert str(REFUSAL_REASON) in html
    assert reverse("new_pro_engagement", args=[engagement]) not in html
    assert reverse("create_pro_engagement", args=[engagement]) not in html


@pytest.mark.django_db
@pytest.mark.parametrize("user", ["pro", "beneficiary"])
def test_new_structure_engagement_shows_signed_in_user_no_button_to_mobilize_a_structure(
    client, request, user
):
    client.force_login(request.getfixturevalue(user))

    html = client.get(reverse("new_structure_engagement")).content.decode()

    assert reverse("new_pro_engagement", args=["mobilize_structure"]) not in html
    assert reverse("create_pro_engagement", args=["mobilize_structure"]) not in html
    assert "Rejoindre la coalition" not in html


@pytest.mark.django_db
@pytest.mark.parametrize("page", ["coalition_home", "html_sitemap"])
def test_pages_link_new_structure_engagement(client, page):
    html = client.get(reverse(page)).content.decode()

    assert f'href="{reverse("new_structure_engagement")}"' in html


def _signature_data(**overrides):
    return {
        "first_name": "Manon",
        "last_name": "Desbordes",
        "email": "manon@example.com",
        "structure_name": "Latitudes",
        "newsletter_consent": "on",
        "data_policy_accepted": "on",
        **overrides,
    }


@pytest.mark.django_db
def test_new_manifeste_signature_get(client):
    assert client.get(reverse("new_manifeste_signature")).status_code == 200


@pytest.mark.django_db
def test_new_manifeste_signature_ties_each_label_to_its_own_field(client):
    """The page holds the form twice, for small and large screens: with the same ids, the labels
    of the second would name the fields of the first."""
    html = client.get(reverse("new_manifeste_signature")).content.decode()

    ids = re.findall(r'<input[^>]* id="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    label_targets = re.findall(r'<label[^>]* for="([^"]+)"', html)
    assert {"id_first_name", "mobile_first_name"} <= set(label_targets)


@pytest.mark.django_db
@override_settings(BREVO_SYNC_ENABLED=True)
def test_create_manifeste_signature_valid_pushes_brevo_contact_and_redirects(client):
    with patch(
        "techpourtoutes.views.coalition_views.upsert_manifeste_signatory_task"
    ) as mock_task:
        response = client.post(reverse("create_manifeste_signature"), data=_signature_data())

    assert response["HX-Redirect"] == reverse("show_manifeste_signature")
    mock_task.delay.assert_called_once_with(
        first_name="Manon",
        last_name="Desbordes",
        email="manon@example.com",
        structure_name="Latitudes",
    )
    assert not User.objects.filter(email="manon@example.com").exists()
    signature = ManifesteSignature.objects.get()
    assert signature.first_name == "Manon"
    assert signature.last_name == "Desbordes"
    assert signature.email == "manon@example.com"
    assert signature.structure_name == "Latitudes"


@pytest.mark.django_db
@override_settings(BREVO_SYNC_ENABLED=False)
def test_create_manifeste_signature_skips_task_when_sync_disabled(client):
    with patch(
        "techpourtoutes.views.coalition_views.upsert_manifeste_signatory_task"
    ) as mock_task:
        response = client.post(reverse("create_manifeste_signature"), data=_signature_data())

    assert response["HX-Redirect"] == reverse("show_manifeste_signature")
    mock_task.delay.assert_not_called()


@pytest.mark.django_db
@override_settings(BREVO_SYNC_ENABLED=True)
def test_create_manifeste_signature_without_newsletter_consent_skips_task(client):
    data = _signature_data()
    del data["newsletter_consent"]
    with patch(
        "techpourtoutes.views.coalition_views.upsert_manifeste_signatory_task"
    ) as mock_task:
        response = client.post(reverse("create_manifeste_signature"), data=data)

    assert response["HX-Redirect"] == reverse("show_manifeste_signature")
    mock_task.delay.assert_not_called()
    assert ManifesteSignature.objects.count() == 1


@pytest.mark.django_db
@override_settings(BREVO_SYNC_ENABLED=True)
def test_create_manifeste_signature_again_looks_the_same_and_only_subscribes(client):
    without_newsletter = _signature_data()
    del without_newsletter["newsletter_consent"]
    url = reverse("create_manifeste_signature")
    with patch(
        "techpourtoutes.views.coalition_views.upsert_manifeste_signatory_task"
    ) as mock_task:
        first = client.post(url, data=without_newsletter)
        first_page = client.get(first["HX-Redirect"])
        again = client.post(url, data=without_newsletter)
        again_page = client.get(again["HX-Redirect"])
        mock_task.delay.assert_not_called()
        client.post(url, data=_signature_data(email="Manon@Example.com", structure_name="Inria"))

    assert again["HX-Redirect"] == first["HX-Redirect"]
    assert again_page.content == first_page.content
    assert ManifesteSignature.objects.get().structure_name == "Latitudes"
    mock_task.delay.assert_called_once()


@pytest.mark.django_db
def test_create_manifeste_signature_invalid_rerenders_with_errors(client):
    response = client.post(
        reverse("create_manifeste_signature"), data=_signature_data(email="not-an-email")
    )
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not ManifesteSignature.objects.exists()


@pytest.mark.django_db
def test_create_manifeste_signature_requires_the_data_policy(client):
    data = _signature_data()
    del data["data_policy_accepted"]

    response = client.post(reverse("create_manifeste_signature"), data=data)

    assert list(response.context["form"].errors) == ["data_policy_accepted"]
    assert f"href='{reverse('donnees_personnelles')}'" in response.content.decode()
    assert not ManifesteSignature.objects.exists()


@pytest.mark.django_db
@override_settings(SITE_URL="https://example.test")
def test_show_manifeste_signature_linkedin_share_url(client):
    response = client.get(reverse("show_manifeste_signature"))
    assert response.context["linkedin_share_url"] == (
        "https://www.linkedin.com/sharing/share-offsite/?url=https://example.test/notre-manifeste/"
    )


@pytest.mark.django_db
def test_show_manifeste_signature_returns_200(client):
    assert client.get(reverse("show_manifeste_signature")).status_code == 200
