import re
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse
from django.utils import timezone
from waffle.testutils import override_switch

from techpourtoutes.models import User

NEW_URL = "/rejoindre-le-discord/"
CREATE_URL = "/rejoindre-le-discord/connexion/"
REDIRECT_URI = f"https://techpourtoutes.test{CREATE_URL}"
MODAL_URL = "/rejoindre-le-discord/modale/"
ACCEPTANCE_URL = "/rejoindre-le-discord/conditions/"
JOIN_SERVICE = "techpourtoutes.views.training_ambassador.discord_views.JoinDiscordServer"
MEMBERSHIP_SERVICE = (
    "techpourtoutes.views.training_ambassador.discord_views.CheckDiscordGuildMembership"
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("discord_settings")]


@pytest.fixture(autouse=True)
def site_url(settings):
    settings.SITE_URL = "https://techpourtoutes.test"


@pytest.fixture(autouse=True)
def discord_switch(db):
    with override_switch("discord", active=True):
        yield


@pytest.fixture
def signed_in(client, training_ambassador):
    client.force_login(training_ambassador)
    return client


@pytest.fixture
def accepted_terms(training_ambassador):
    training_ambassador.discord_terms_accepted_at = timezone.now()
    training_ambassador.save()


def _start_authorization(client):
    """Goes through `new_discord_membership` and returns the state Discord would hand back."""
    location = client.get(NEW_URL)["Location"]
    return parse_qs(urlsplit(location).query)["state"][0]


def _messages(response):
    return [str(message) for message in get_messages(response.wsgi_request)]


@pytest.mark.parametrize("url", [MODAL_URL, NEW_URL, CREATE_URL])
def test_discord_membership_routes_do_not_exist_while_the_switch_is_off(signed_in, url):
    with override_switch("discord", active=False):
        assert signed_in.get(url).status_code == 404


def test_create_discord_terms_acceptance_does_not_exist_while_the_switch_is_off(signed_in):
    with override_switch("discord", active=False):
        assert signed_in.post(ACCEPTANCE_URL, {"accepted": "on"}).status_code == 404


def test_create_discord_terms_acceptance_turns_a_beneficiary_away(client, beneficiary):
    client.force_login(beneficiary)

    response = client.post(ACCEPTANCE_URL, {"accepted": "on"})

    assert response["Location"] == reverse("show_account")
    beneficiary.refresh_from_db()
    assert beneficiary.discord_terms_accepted_at is None


def test_create_discord_terms_acceptance_takes_a_post(signed_in):
    assert signed_in.get(ACCEPTANCE_URL, {"accepted": "on"}).status_code == 405


def test_create_discord_terms_acceptance_records_it_and_sends_her_to_discord(
    signed_in, training_ambassador
):
    response = signed_in.post(ACCEPTANCE_URL, {"accepted": "on"})

    assert response["HX-Redirect"] == NEW_URL
    training_ambassador.refresh_from_db()
    assert training_ambassador.discord_terms_accepted_at is not None


def test_create_discord_terms_acceptance_asks_again_while_the_box_is_not_ticked(
    signed_in, training_ambassador
):
    response = signed_in.post(ACCEPTANCE_URL, {})

    assert "HX-Redirect" not in response
    content = response.content.decode()
    assert "Rejoindre la communauté sur Discord" in content
    assert "La case doit être cochée pour rejoindre le serveur Discord." in content
    training_ambassador.refresh_from_db()
    assert training_ambassador.discord_terms_accepted_at is None


def test_new_discord_membership_sends_a_visitor_to_the_login_and_back(client):
    response = client.get(NEW_URL)

    assert response["Location"] == f"{reverse('login_request')}?next={NEW_URL}"


@pytest.mark.parametrize("url", [MODAL_URL, NEW_URL, CREATE_URL])
def test_discord_membership_routes_turn_a_beneficiary_away(client, beneficiary, url):
    client.force_login(beneficiary)

    assert client.get(url)["Location"] == reverse("show_account")


def test_new_discord_membership_turns_away_a_training_ambassador_not_approved(
    client, training_ambassador
):
    training_ambassador.training_ambassador_status = User.TrainingAmbassadorStatus.PENDING
    training_ambassador.save()
    client.force_login(training_ambassador)

    assert client.get(NEW_URL)["Location"] == reverse("show_account")


@pytest.mark.parametrize(
    ("is_beneficiary", "wording"),
    [(True, "qui t'est dédié"), (False, "qui vous est dédié")],
)
def test_new_discord_membership_modal_speaks_to_her_in_her_own_register(
    signed_in, training_ambassador, is_beneficiary, wording
):
    training_ambassador.is_beneficiary = is_beneficiary
    training_ambassador.save()

    content = signed_in.get(MODAL_URL).content.decode()

    assert "Rejoindre la communauté sur Discord" in content
    assert wording in content


def test_new_discord_membership_modal_asks_her_to_acknowledge_discord_before_joining(
    signed_in,
):
    content = signed_in.get(MODAL_URL).content.decode()

    form = re.search(r"<form[^>]*>.*?</form>", content, re.DOTALL).group(0)
    assert f'hx-post="{ACCEPTANCE_URL}"' in form
    assert re.search(r'<input[^>]*type="checkbox"[^>]*name="accepted"', form)
    assert "plateforme indépendante de TechPourToutes" in form
    assert "Rejoindre le serveur Discord" in form


def test_new_discord_membership_turns_away_one_who_did_not_accept_the_terms(signed_in):
    response = signed_in.get(NEW_URL)

    assert response["Location"] == reverse("show_account")
    assert _messages(response) == [
        "Merci d'accepter les conditions avant de rejoindre le serveur Discord."
    ]


@pytest.mark.usefixtures("accepted_terms")
def test_new_discord_membership_asks_discord_to_let_us_add_her_to_the_server(signed_in):
    response = signed_in.get(NEW_URL)

    location = urlsplit(response["Location"])
    query = parse_qs(location.query)
    assert f"{location.scheme}://{location.netloc}{location.path}" == (
        "https://discord.com/oauth2/authorize"
    )
    assert query["client_id"] == ["client-id"]
    assert query["response_type"] == ["code"]
    assert query["scope"] == ["identify guilds.join"]
    assert query["redirect_uri"] == [REDIRECT_URI]
    assert query["state"] == [signed_in.session["discord_oauth_state"]]
    assert "prompt" not in query


@pytest.fixture
def linked(training_ambassador):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()


@pytest.mark.usefixtures("accepted_terms", "linked")
def test_new_discord_membership_opens_the_server_straight_to_a_member_with_her_role(signed_in):
    with patch(MEMBERSHIP_SERVICE) as membership:
        membership.return_value = MagicMock(success=True, member_with_role=True)
        response = signed_in.get(NEW_URL)

    membership.assert_called_once_with(user_id=1234)
    assert response["Location"] == "https://discord.com/channels/42"
    assert "discord_oauth_state" not in signed_in.session


@pytest.mark.usefixtures("accepted_terms", "linked")
def test_new_discord_membership_spares_the_consent_screen_to_one_linked_who_left(signed_in):
    with patch(MEMBERSHIP_SERVICE) as membership:
        membership.return_value = MagicMock(success=True, member_with_role=False)
        response = signed_in.get(NEW_URL)

    location = urlsplit(response["Location"])
    assert location.netloc == "discord.com"
    assert parse_qs(location.query)["prompt"] == ["none"]


@pytest.mark.usefixtures("accepted_terms", "linked")
def test_new_discord_membership_goes_through_discord_when_it_cannot_tell_her_membership(
    signed_in,
):
    with patch(MEMBERSHIP_SERVICE) as membership:
        membership.return_value = MagicMock(success=False, member_with_role=None)
        response = signed_in.get(NEW_URL)

    assert parse_qs(urlsplit(response["Location"]).query)["prompt"] == ["none"]


@pytest.mark.usefixtures("accepted_terms")
def test_new_discord_membership_asks_nothing_of_the_bot_for_one_never_linked(signed_in):
    with patch(MEMBERSHIP_SERVICE) as membership:
        signed_in.get(NEW_URL)

    membership.assert_not_called()


@pytest.mark.usefixtures("accepted_terms")
def test_create_discord_membership_joins_the_server_and_opens_it(signed_in, training_ambassador):
    state = _start_authorization(signed_in)

    with patch(JOIN_SERVICE) as join:
        join.return_value = MagicMock(failure=False)
        response = signed_in.get(CREATE_URL, {"code": "the-code", "state": state})

    join.assert_called_once_with(
        user=training_ambassador, code="the-code", redirect_uri=REDIRECT_URI
    )
    assert response["Location"] == "https://discord.com/channels/42"


@pytest.mark.usefixtures("accepted_terms")
def test_create_discord_membership_relays_why_she_could_not_join(signed_in):
    state = _start_authorization(signed_in)

    with patch(JOIN_SERVICE) as join:
        join.return_value = MagicMock(failure=True, errors=["Discord est indisponible."])
        response = signed_in.get(CREATE_URL, {"code": "the-code", "state": state})

    assert response["Location"] == reverse("show_account")
    assert _messages(response) == ["Discord est indisponible."]


@pytest.mark.usefixtures("accepted_terms")
def test_create_discord_membership_rejects_a_state_it_did_not_issue(signed_in):
    _start_authorization(signed_in)

    with patch(JOIN_SERVICE) as join:
        response = signed_in.get(CREATE_URL, {"code": "the-code", "state": "forged"})

    join.assert_not_called()
    assert response["Location"] == reverse("show_account")


@pytest.mark.usefixtures("accepted_terms")
def test_create_discord_membership_accepts_a_state_only_once(signed_in):
    state = _start_authorization(signed_in)

    with patch(JOIN_SERVICE) as join:
        join.return_value = MagicMock(failure=False)
        signed_in.get(CREATE_URL, {"code": "the-code", "state": state})
        signed_in.get(CREATE_URL, {"code": "the-code", "state": state})

    join.assert_called_once()


@pytest.mark.usefixtures("accepted_terms")
def test_create_discord_membership_lets_her_decline_on_discord(signed_in):
    state = _start_authorization(signed_in)

    with patch(JOIN_SERVICE) as join:
        response = signed_in.get(CREATE_URL, {"error": "access_denied", "state": state})

    join.assert_not_called()
    assert response["Location"] == reverse("show_account")
