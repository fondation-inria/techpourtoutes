from datetime import timedelta
from unittest.mock import patch
from urllib.parse import quote, urlencode

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from techpourtoutes.models import Event, SavedEvent, SavedJobPosting
from techpourtoutes.models.user import VERIFICATION_CODE_MAX_ATTEMPTS
from techpourtoutes.tests.models.test_event import build_event


@pytest.mark.django_db
def test_login_request_get_renders_form(client):
    response = client.get(reverse("login_request"))

    assert response.status_code == 200
    assert "form" in response.context


@pytest.mark.django_db
def test_login_request_get_with_safe_next_propagates_to_template(client):
    response = client.get(reverse("login_request") + "?next=/mentorer/")

    assert response.status_code == 200
    assert response.context["next"] == "/mentorer/"


@pytest.mark.django_db
def test_login_request_get_strips_external_next(client):
    response = client.get(reverse("login_request") + "?next=https://evil.com/x")

    assert response.status_code == 200
    assert response.context["next"] == ""


@pytest.mark.django_db
def test_login_request_get_with_back_param_propagates_to_template(client):
    response = client.get(reverse("login_request") + "?back=/mentorer/")

    assert response.status_code == 200
    assert response.context["back"] == "/mentorer/"


@pytest.mark.django_db
def test_login_request_get_strips_external_back(client):
    response = client.get(reverse("login_request") + "?back=https://evil.com/x")

    assert response.status_code == 200
    assert response.context["back"] == ""


@pytest.mark.django_db
def test_login_request_get_ignores_referer_for_back(client):
    response = client.get(reverse("login_request"), HTTP_REFERER="/mentorer/")

    assert response.status_code == 200
    assert response.context["back"] == ""


@pytest.mark.django_db
def test_login_request_close_button_points_to_back(client):
    response = client.get(reverse("login_request") + "?back=/mentorer/")

    html = response.content.decode()
    close_link_index = html.find('aria-label="Fermer"')
    assert 'href="/mentorer/"' in html[max(0, close_link_index - 700) : close_link_index]


@pytest.mark.django_db
def test_login_request_shows_beneficiary_button(client):
    response = client.get(reverse("login_request"))

    assert "Je veux bénéficier du programme" in response.content.decode()


@pytest.mark.django_db
def test_login_request_get_renders_next_hidden_input(client):
    response = client.get(reverse("login_request") + "?next=/mentorer/")

    assert 'name="next" value="/mentorer/"' in response.content.decode()


@pytest.mark.django_db
def test_login_request_get_while_authenticated_redirects_to_account(client, pro):
    client.force_login(pro.user)

    response = client.get(reverse("login_request"))

    assert response.status_code == 302
    assert response["Location"] == reverse("show_account")


@pytest.mark.django_db
def test_login_request_while_authenticated_follows_a_safe_next(client, pro):
    """A link from a moderation email lands on the page it points to, already signed in or not."""
    client.force_login(pro.user)

    response = client.get(reverse("login_request") + "?next=/admin/")

    assert response.status_code == 302
    assert response["Location"] == "/admin/"


@pytest.mark.django_db
def test_login_request_while_authenticated_ignores_an_external_next(client, pro):
    client.force_login(pro.user)

    response = client.get(reverse("login_request") + "?next=https://evil.com/x")

    assert response["Location"] == reverse("show_account")


@pytest.mark.django_db
def test_login_request_post_with_known_email_sends_code(client, pro):
    response = client.post(reverse("login_request"), data={"email": pro.user.email})

    assert response.status_code == 302
    assert response["Location"] == reverse("login_code")
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [pro.user.email]
    pro.refresh_from_db()
    assert pro.user.login_code_hash != ""


@pytest.mark.django_db
def test_login_request_post_with_known_email_in_another_case_sends_code(client, pro):
    response = client.post(reverse("login_request"), data={"email": pro.user.email.upper()})

    assert response.status_code == 302
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [pro.user.email]
    pro.refresh_from_db()
    assert pro.user.login_code_hash != ""


@pytest.mark.django_db
@patch("techpourtoutes.models.user.generate_numeric_code", return_value="123456")
def test_login_request_post_email_contains_the_code(_code, client, pro):
    client.post(reverse("login_request"), data={"email": pro.user.email})

    assert "123456" in mail.outbox[0].alternatives[0][0]


@pytest.mark.django_db
def test_login_request_post_for_pro_sends_vouvoiement_email(client, pro):
    client.post(reverse("login_request"), data={"email": pro.user.email})

    assert mail.outbox[0].subject == "Votre code de connexion à TechPourToutes"


@pytest.mark.django_db
def test_login_request_post_with_unknown_email_sends_nothing(client):
    response = client.post(reverse("login_request"), data={"email": "ghost@example.com"})

    assert response.status_code == 302
    assert response["Location"] == reverse("login_code")
    assert mail.outbox == []


@pytest.mark.django_db
def test_login_request_post_stores_safe_next_in_session(client, pro):
    client.post(reverse("login_request"), data={"email": pro.user.email, "next": "/mentorer/"})

    assert client.session["login_next"] == "/mentorer/"


@pytest.mark.django_db
def test_login_request_post_strips_external_next_from_session(client, pro):
    client.post(
        reverse("login_request"), data={"email": pro.user.email, "next": "https://evil.com/x"}
    )

    assert client.session["login_next"] == ""


@pytest.mark.django_db
def test_login_request_post_with_back_carries_it_to_code_page(client):
    response = client.post(
        reverse("login_request"), data={"email": "ghost@example.com", "back": "/mentorer/"}
    )

    assert response.status_code == 302
    assert response["Location"] == f"{reverse('login_code')}?back=%2Fmentorer%2F"


@pytest.mark.django_db
def test_login_request_post_strips_external_back(client):
    response = client.post(
        reverse("login_request"),
        data={"email": "ghost@example.com", "back": "https://evil.com/x"},
    )

    assert response.status_code == 302
    assert response["Location"] == reverse("login_code")


@pytest.mark.django_db
def test_login_request_post_from_code_page_shows_resend_message(client):
    referer = f"{settings.SITE_URL}{reverse('login_code')}"
    response = client.post(
        reverse("login_request"),
        data={"email": "ghost@example.com"},
        HTTP_REFERER=referer,
    )

    assert response.status_code == 302
    stored = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("Un nouveau code a été envoyé par mail." in m for m in stored)


@pytest.mark.django_db
def test_login_request_post_with_inactive_user_sends_nothing(client, inactive_user):
    response = client.post(reverse("login_request"), data={"email": inactive_user.email})

    assert response.status_code == 302
    assert response["Location"] == reverse("login_code")
    assert mail.outbox == []


@pytest.mark.django_db
def test_sidebar_login_link_carries_current_page_as_back(client):
    response = client.get(reverse("new_mentor"))

    assert response.status_code == 200
    expected_href = f"{reverse('login_request')}?back={quote(reverse('new_mentor'))}"
    assert expected_href in response.content.decode()


def _start_login(client, email, next_url=""):
    session = client.session
    session["login_email"] = email
    if next_url:
        session["login_next"] = next_url
    session.save()


@pytest.mark.django_db
def test_login_code_without_session_redirects(client):
    response = client.get(reverse("login_code"))

    assert response.status_code == 302
    assert response["Location"] == reverse("login_request")


@pytest.mark.django_db
def test_login_code_with_session_renders_masked_email(client):
    _start_login(client, "alice@example.com")

    response = client.get(reverse("login_code"))

    assert response.status_code == 200
    assert "form" in response.context
    assert response.context["masked_recipient"] in response.content.decode()


@pytest.mark.django_db
def test_login_code_while_authenticated_redirects_to_account(client, pro):
    client.force_login(pro.user)

    response = client.get(reverse("login_code"))

    assert response.status_code == 302
    assert response["Location"] == reverse("show_account")


@pytest.mark.django_db
def test_login_code_post_valid_logs_user_in(client, pro):
    code = pro.user.issue_login_code()
    _start_login(client, pro.user.email)

    response = client.post(reverse("login_code"), data={"code": code})

    assert response.status_code == 302
    assert response["Location"] == reverse("show_account")
    assert client.session.get("_auth_user_id") == str(pro.pk)
    assert "login_email" not in client.session
    pro.refresh_from_db()
    assert pro.user.login_code_hash == ""


@pytest.mark.django_db
def test_login_code_post_valid_redirects_to_session_next(client, pro):
    code = pro.user.issue_login_code()
    _start_login(client, pro.user.email, next_url="/mentorer/")

    response = client.post(reverse("login_code"), data={"code": code})

    assert response.status_code == 302
    assert response["Location"] == "/mentorer/"


@pytest.mark.django_db
def test_login_code_post_wrong_code_shows_error(client, pro):
    pro.user.issue_login_code()
    _start_login(client, pro.user.email)

    response = client.post(reverse("login_code"), data={"code": "000000"})

    assert response.status_code == 200
    assert response.context["form"].errors["code"]
    assert client.session.get("_auth_user_id") is None


@pytest.mark.django_db
def test_login_code_post_expired_code_does_not_log_in(client, pro):
    code = pro.user.issue_login_code()
    pro.user.login_code_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()
    _start_login(client, pro.user.email)

    response = client.post(reverse("login_code"), data={"code": code})

    assert response.status_code == 200
    assert client.session.get("_auth_user_id") is None


@pytest.mark.django_db
def test_login_code_post_clears_code_after_max_attempts(client, pro):
    pro.user.issue_login_code()
    pro.user.login_code_attempts = VERIFICATION_CODE_MAX_ATTEMPTS - 1
    pro.save()
    _start_login(client, pro.user.email)

    client.post(reverse("login_code"), data={"code": "000000"})

    pro.refresh_from_db()
    assert pro.user.login_code_hash == ""


@pytest.mark.django_db
def test_login_code_close_button_points_to_back(client):
    _start_login(client, "alice@example.com")

    response = client.get(reverse("login_code") + "?back=/mentorer/")

    html = response.content.decode()
    close_link_index = html.find('aria-label="Fermer"')
    assert 'href="/mentorer/"' in html[max(0, close_link_index - 700) : close_link_index]


@pytest.mark.django_db
def test_login_verify_with_valid_token_logs_user_in(client, pro):
    plaintext = pro.user.issue_login_token()

    response = client.get(reverse("login_verify", args=[plaintext]))

    assert response.status_code == 302
    assert response["Location"] == reverse("show_account")
    assert client.session.get("_auth_user_id") == str(pro.pk)


@pytest.mark.django_db
def test_login_verify_adds_success_message(client, pro):
    plaintext = pro.user.issue_login_token()

    response = client.get(reverse("login_verify", args=[plaintext]))

    stored = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("Bienvenue !" in m for m in stored)


@pytest.mark.django_db
def test_login_verify_redirects_to_safe_next(client, pro):
    plaintext = pro.user.issue_login_token()

    response = client.get(reverse("login_verify", args=[plaintext]) + "?next=/mentorer/")

    assert response.status_code == 302
    assert response["Location"] == "/mentorer/"


@pytest.mark.django_db
def test_login_verify_strips_external_next(client, pro):
    plaintext = pro.user.issue_login_token()

    response = client.get(reverse("login_verify", args=[plaintext]) + "?next=https://evil.com/")

    assert response.status_code == 302
    assert response["Location"] == reverse("show_account")


@pytest.mark.django_db
def test_login_verify_with_garbage_token_redirects_to_login(client):
    response = client.get(reverse("login_verify", args=["not-a-token"]))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login_request"))
    assert client.session.get("_auth_user_id") is None


@pytest.mark.django_db
def test_login_verify_with_expired_token_does_not_log_in(client, pro):
    plaintext = pro.user.issue_login_token()
    pro.user.login_token_expires_at = timezone.now() - timedelta(minutes=1)
    pro.save()

    response = client.get(reverse("login_verify", args=[plaintext]))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login_request"))
    assert client.session.get("_auth_user_id") is None


@pytest.mark.django_db
def test_login_verify_with_already_used_token_does_not_log_in(client, pro):
    plaintext = pro.user.issue_login_token()
    client.get(reverse("login_verify", args=[plaintext]))
    client.logout()

    response = client.get(reverse("login_verify", args=[plaintext]))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login_request"))
    assert client.session.get("_auth_user_id") is None


@pytest.mark.django_db
def test_login_verify_while_another_user_authenticated_logs_them_out_and_logs_in_token_user(
    client, pro
):
    User = get_user_model()
    other_user = User.objects.create_user(
        username="other@example.com",
        email="other@example.com",
        first_name="Other",
        last_name="User",
    )
    plaintext = pro.user.issue_login_token()
    client.force_login(other_user)

    response = client.get(reverse("login_verify", args=[plaintext]))

    assert response.status_code == 302
    assert client.session.get("_auth_user_id") == str(pro.pk)


@pytest.mark.django_db
def test_login_verify_invalid_token_preserves_next(client):
    response = client.get(reverse("login_verify", args=["garbage"]) + "?next=/mentorer/")

    assert response.status_code == 302
    assert "next=%2Fmentorer%2F" in response["Location"]


@pytest.mark.django_db
def test_destroy_session_logs_user_out(client, pro):
    client.force_login(pro.user)
    assert client.session.get("_auth_user_id") == str(pro.pk)

    response = client.post(reverse("destroy_session"))

    assert response.status_code == 302
    assert response["Location"] == "/"
    assert client.session.get("_auth_user_id") is None


@pytest.mark.django_db
def test_destroy_session_adds_success_message(client, pro):
    client.force_login(pro.user)

    response = client.post(reverse("destroy_session"))

    stored = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("Au revoir - Déconnexion réalisée avec succès" in m for m in stored)


@pytest.mark.django_db
def test_destroy_session_get_not_allowed(client, pro):
    client.force_login(pro.user)

    response = client.get(reverse("destroy_session"))

    assert response.status_code == 405


@pytest.mark.django_db
def test_login_to_jobirl_requires_login(client):
    response = client.get(reverse("login_to_jobirl"))

    assert response.status_code == 302
    assert reverse("login_request") in response["Location"]


@pytest.mark.django_db
@override_settings(JOBIRL_URL="https://jobirl.test")
def test_login_to_jobirl_redirects_to_jobirl_url(client, pro):
    with patch("techpourtoutes.views.auth_views.RefreshAccessToken") as MockRefresh:
        MockRefresh.return_value.success = True
        MockRefresh.return_value.failure = False
        MockRefresh.return_value.token = "new-token-xyz"
        client.force_login(pro.user)

        response = client.get(reverse("login_to_jobirl"))

    assert response.status_code == 302
    assert response["Location"] == "https://jobirl.test/techpourtoutes/auth/new-token-xyz"


@pytest.mark.django_db
def test_login_to_jobirl_shows_error_on_service_failure(client, pro):
    with patch("techpourtoutes.views.auth_views.RefreshAccessToken") as MockRefresh:
        MockRefresh.return_value.success = False
        MockRefresh.return_value.failure = True
        MockRefresh.return_value.errors = ["Erreur de connexion à Jobirl"]
        client.force_login(pro.user)

        response = client.get(reverse("login_to_jobirl"))

    stored = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("Erreur de connexion à Jobirl" in m for m in stored)
    assert response.status_code == 302
    assert response["Location"] == reverse("show_account")


@pytest.mark.django_db
@override_settings(JOBIRL_URL="https://jobirl.test")
def test_login_to_jobirl_redirects_to_jobirl_url_for_beneficiary(client, beneficiary):
    with patch("techpourtoutes.views.auth_views.RefreshAccessToken") as MockRefresh:
        MockRefresh.return_value.success = True
        MockRefresh.return_value.failure = False
        MockRefresh.return_value.token = "new-token-xyz"
        client.force_login(beneficiary.user)

        response = client.get(reverse("login_to_jobirl"))

    assert response.status_code == 302
    assert response["Location"] == "https://jobirl.test/techpourtoutes/auth/new-token-xyz"


# ------------------- the event a visitor bookmarked before logging in -------------------


@pytest.fixture
def approved_salon(pro):
    event = build_event(pro, title="Salon des métiers du numérique", status=Event.Status.APPROVED)
    event.save()
    return event


def _ask_for_a_code(client, user, saved_event=""):
    """Go through the login request the modal sends her to, then read the code it mailed."""
    client.post(reverse("login_request"), data={"email": user.email, "saved_event": saved_event})
    return user.issue_login_code()


@pytest.mark.django_db
def test_login_request_hands_the_bookmarked_event_to_the_code_screen(
    client, beneficiary, approved_salon
):
    _ask_for_a_code(client, beneficiary.user, saved_event=str(approved_salon.pk))

    assert client.session["login_saved_event"] == str(approved_salon.pk)


@pytest.mark.django_db
def test_login_code_saves_the_event_bookmarked_before_the_login(
    client, beneficiary, approved_salon
):
    code = _ask_for_a_code(client, beneficiary.user, saved_event=str(approved_salon.pk))

    client.post(reverse("login_code"), data={"code": code})

    assert list(beneficiary.saved_events.all()) == [approved_salon]
    assert "login_saved_event" not in client.session


@pytest.mark.django_db
def test_login_code_announces_the_saved_event_on_the_account_page(
    client, beneficiary, approved_salon
):
    code = _ask_for_a_code(client, beneficiary.user, saved_event=str(approved_salon.pk))

    response = client.post(reverse("login_code"), data={"code": code}, follow=True)

    assert "Événement enregistré" in response.content.decode()


@pytest.mark.django_db
def test_login_code_keeps_an_event_already_saved(client, beneficiary, approved_salon):
    SavedEvent.objects.toggle(event=approved_salon, beneficiary=beneficiary)
    code = _ask_for_a_code(client, beneficiary.user, saved_event=str(approved_salon.pk))

    client.post(reverse("login_code"), data={"code": code})

    assert SavedEvent.objects.count() == 1


@pytest.mark.django_db
def test_login_code_saves_no_event_for_a_pro(client, pro, approved_salon):
    code = _ask_for_a_code(client, pro.user, saved_event=str(approved_salon.pk))

    client.post(reverse("login_code"), data={"code": code})

    assert SavedEvent.objects.count() == 0


@pytest.mark.django_db
def test_login_code_shrugs_off_a_bookmarked_event_that_is_not_an_event(client, beneficiary):
    code = _ask_for_a_code(client, beneficiary.user, saved_event="banane")

    response = client.post(reverse("login_code"), data={"code": code})

    assert response.status_code == 302
    assert list(beneficiary.saved_events.all()) == []


@pytest.mark.django_db
def test_login_code_prefers_her_saved_events_over_the_page_she_was_headed_to(
    client, beneficiary, approved_salon
):
    client.post(
        reverse("login_request"),
        data={
            "email": beneficiary.user.email,
            "saved_event": str(approved_salon.pk),
            "next": reverse("home"),
        },
    )
    code = beneficiary.user.issue_login_code()

    response = client.post(reverse("login_code"), data={"code": code})

    assert response["Location"] == reverse("index_beneficiary_events")


@pytest.mark.django_db
def test_login_code_leaves_a_pro_on_her_account_page(client, pro, approved_salon):
    code = _ask_for_a_code(client, pro.user, saved_event=str(approved_salon.pk))

    response = client.post(reverse("login_code"), data={"code": code})

    assert response["Location"] == reverse("show_account")


# ------------------- the job posting a visitor saved before logging in -------------------


def _ask_for_a_code_saving(client, user, job_posting):
    """Go through the login request the modal sends her to, then read the code it mailed."""
    client.post(
        reverse("login_request"),
        data={"email": user.email, "saved_job_posting": str(job_posting.pk)},
    )
    return user.issue_login_code()


@pytest.mark.django_db
def test_login_request_carries_the_saved_job_posting_onto_its_form(client, job_posting):
    response = client.get(reverse("login_request"), {"saved_job_posting": str(job_posting.pk)})

    assert f'name="saved_job_posting" value="{job_posting.pk}"' in response.content.decode()


@pytest.mark.django_db
def test_login_code_saves_the_job_posting_saved_before_the_login(client, beneficiary, job_posting):
    code = _ask_for_a_code_saving(client, beneficiary.user, job_posting)

    client.post(reverse("login_code"), data={"code": code})

    assert list(beneficiary.saved_job_postings.all()) == [job_posting]
    assert "login_saved_job_posting" not in client.session


@pytest.mark.django_db
def test_login_code_lands_on_the_saved_job_posting(client, beneficiary, job_posting):
    code = _ask_for_a_code_saving(client, beneficiary.user, job_posting)

    response = client.post(reverse("login_code"), data={"code": code})

    assert response["Location"] == reverse("show_job_posting", args=[job_posting.pk])
    assert "Offre enregistrée" in [str(message) for message in get_messages(response.wsgi_request)]


_WAY_BACK = "/stages-alternances-emplois/1/?back=%2Fstages-alternances-emplois%2F%3Fq%3Dweb"


@pytest.mark.django_db
def test_login_code_form_keeps_the_way_back(client, beneficiary):
    client.post(
        reverse("login_request"), data={"email": beneficiary.user.email, "back": _WAY_BACK}
    )

    content = client.get(reverse("login_code"), {"back": _WAY_BACK}).content.decode()

    assert f'action="{reverse("login_code")}?back={quote(_WAY_BACK, safe="")}"' in content


@pytest.mark.django_db
def test_login_code_lands_back_where_she_saved_the_job_posting(client, beneficiary, job_posting):
    code = _ask_for_a_code_saving(client, beneficiary.user, job_posting)

    response = client.post(
        f"{reverse('login_code')}?{urlencode({'back': _WAY_BACK})}", {"code": code}
    )

    assert response["Location"] == _WAY_BACK


@pytest.mark.django_db
def test_login_code_keeps_a_job_posting_already_saved(client, beneficiary, job_posting):
    SavedJobPosting.objects.toggle(job_posting=job_posting, beneficiary=beneficiary)
    code = _ask_for_a_code_saving(client, beneficiary.user, job_posting)

    client.post(reverse("login_code"), data={"code": code})

    assert SavedJobPosting.objects.count() == 1


@pytest.mark.django_db
def test_login_code_saves_no_job_posting_for_a_pro(client, pro, job_posting):
    code = _ask_for_a_code_saving(client, pro.user, job_posting)

    response = client.post(reverse("login_code"), data={"code": code})

    assert SavedJobPosting.objects.count() == 0
    assert response["Location"] == reverse("show_account")


@pytest.mark.django_db
def test_login_code_shrugs_off_a_saved_job_posting_that_is_not_one(client, beneficiary):
    client.post(
        reverse("login_request"),
        data={"email": beneficiary.user.email, "saved_job_posting": "banane"},
    )
    code = beneficiary.user.issue_login_code()

    response = client.post(reverse("login_code"), data={"code": code})

    assert response["Location"] == reverse("show_account")
