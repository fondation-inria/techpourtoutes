from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import quote

import pytest
from django.core import mail
from django.urls import reverse

from techpourtoutes.models import Event, Level, TrainingAmbassador, TrainingExperience, User
from techpourtoutes.tests.birth_dates import birth_date_for_age
from techpourtoutes.tests.models.test_event import build_event
from techpourtoutes.utils.funnel import FunnelSession
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
)

FUNNEL_URL = "/coalition/devenir-ambassadrice-etudiante/inscription/"
UPSERT_BENEFICIARY = "techpourtoutes.views.training_ambassador.inscription_views.UpsertBeneficiary"
CREATE_TRAINING_AMBASSADOR = (
    "techpourtoutes.views.training_ambassador.inscription_views.CreateTrainingAmbassador"
)
NEW_FUNNEL_URL = "/coalition/devenir-ambassadrice-etudiante/inscription/new/"

_EMAIL = {"email": "lina@example.com"}
_IDENTITY = {
    "civility": "Madame",
    "first_name": "Lina",
    "last_name": "Bernard",
    "manifeste_accepted": "on",
    "terms_accepted": "on",
}

pytestmark = pytest.mark.django_db


def _studies(higher_ed_school, higher_ed_formation, **overrides):
    return {
        "birth_date": birth_date_for_age(20).isoformat(),
        "level": "bac_3",
        "school_id": str(higher_ed_school.pk),
        "school_label": higher_ed_school.display_label,
        "formation_id": str(higher_ed_formation.pk),
        "formation_label": higher_ed_formation.name,
        "phone": "0698765432",
        **overrides,
    }


def _failed(message):
    return SimpleNamespace(success=False, failure=True, errors=[message])


def _funnel(client):
    return FunnelSession(
        SimpleNamespace(session=client.session), "training_ambassador_inscription_funnel"
    )


# Starts the funnel midway, as if she had already answered `steps`.
def _seed_funnel(client, *, current, **steps):
    session = client.session
    funnel = FunnelSession(
        SimpleNamespace(session=session), "training_ambassador_inscription_funnel"
    )
    for step, data in steps.items():
        funnel.save_step(step, data)
    funnel.current_step = current
    session.save()


def _seed_until_studies(client):
    _seed_funnel(client, current="studies", email=_EMAIL, identity=_IDENTITY)


def _post_step(client, step, data=None):
    return client.post(FUNNEL_URL, {"action": step, **(data or {})})


# ------------------- entering -------------------


def test_new_training_ambassador_inscription_funnel_redirects_to_the_funnel(client):
    response = client.get(NEW_FUNNEL_URL)

    assert response.status_code == 302
    assert response["Location"] == FUNNEL_URL


def test_new_training_ambassador_inscription_funnel_starts_over(client):
    _seed_funnel(client, current="identity", email=_EMAIL)

    client.get(NEW_FUNNEL_URL)

    assert _funnel(client).current_step is None
    assert "email" not in _funnel(client).answers


@pytest.mark.parametrize("url", [NEW_FUNNEL_URL, FUNNEL_URL])
def test_training_ambassador_inscription_funnel_sends_a_signed_in_user_to_her_account(
    client, beneficiary, url
):
    client.force_login(beneficiary)

    response = client.get(url)

    assert response["Location"] == reverse("show_account")


def test_get_renders_the_email_step_of_a_fresh_funnel_as_a_coalition_page(client):
    response = client.get(FUNNEL_URL)

    assert response.context["step"] == "email"
    assert "Rejoignez la coalition TechPourToutes" in response.content.decode()
    assert "Votre adresse mail" in response.content.decode()


def test_training_ambassador_inscription_funnel_closes_onto_the_ambassadorship_page(client):
    response = client.get(FUNNEL_URL)

    assert reverse("new_training_ambassador") in response.content.decode()


# ------------------- email and identity -------------------


def test_email_step_advances_to_identity(client):
    response = _post_step(client, "email", _EMAIL)

    assert response.context["step"] == "identity"


def test_an_existing_email_redirects_to_the_login_then_the_screen_to_become_one(client, pro):
    response = _post_step(client, "email", {"email": pro.email})

    assert response["HX-Redirect"].startswith(reverse("login_request"))
    role_screen = reverse("new_training_ambassador_role")
    assert f"next={quote(role_screen, safe='')}" in response["HX-Redirect"]
    assert _funnel(client).answers == {}


# Anyone may post any address: where it sends her must not tell whether its account may take
# the ambassadorship, that is whether she is a young woman studying at a partner school.
def test_an_existing_email_redirects_alike_whether_or_not_she_may_become_an_ambassador(
    client, pro, beneficiary, higher_ed_school, higher_ed_formation
):
    TrainingExperience.objects.create(
        user=beneficiary,
        school=higher_ed_school,
        formation=higher_ed_formation,
        level=Level.BAC_3,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )
    assert beneficiary.may_become_training_ambassador

    for_a_pro = _post_step(client, "email", {"email": pro.email})
    for_a_student = _post_step(client, "email", {"email": beneficiary.email})

    assert for_a_student["HX-Redirect"] == for_a_pro["HX-Redirect"]


def test_identity_step_asks_her_civility_and_the_manifeste(client):
    _seed_funnel(client, current="identity", email=_EMAIL)

    response = _post_step(client, "identity", {**_IDENTITY, "manifeste_accepted": ""})

    assert response.context["step"] == "identity"
    assert "Vous devez adhérer au manifeste pour continuer." in response.content.decode()
    assert 'name="civility"' in response.content.decode()


def test_identity_step_advances_to_her_studies(client):
    _seed_funnel(client, current="identity", email=_EMAIL)

    response = _post_step(client, "identity", _IDENTITY)

    assert response.context["step"] == "studies"


# ------------------- studies -------------------


def test_studies_step_searches_the_whole_higher_ed_catalogue(client):
    _seed_until_studies(client)

    content = client.get(FUNNEL_URL).content.decode()

    assert "scope=higher_ed&" in content
    assert "scope=training_ambassador" not in content
    assert "scope=secondary" not in content
    assert 'name="school_not_found"' in content
    assert "partner_school_missing" not in content
    assert "Rejoindre la coalition" in content


def _not_a_partner(school):
    school.training_ambassador_eligible = False
    school.save()


def _school_not_found(higher_ed_school, higher_ed_formation, **overrides):
    return _studies(
        higher_ed_school,
        higher_ed_formation,
        school_id="",
        school_label="École du bout du monde",
        school_not_found="on",
        **{"postal_code": "29200", **overrides},
    )


def test_studies_step_asks_the_postal_code_of_a_school_not_found(
    client, higher_ed_school, higher_ed_formation
):
    _seed_until_studies(client)

    response = _post_step(
        client, "studies", _school_not_found(higher_ed_school, higher_ed_formation, postal_code="")
    )

    assert response.context["step"] == "studies"
    assert "Indiquez votre code postal." in response.content.decode()
    assert not User.objects.exists()


def _studies_out_of_the_partners(higher_ed_school, higher_ed_formation, way, **overrides):
    if way == "no partner":
        _not_a_partner(higher_ed_school)
        return _studies(higher_ed_school, higher_ed_formation, **overrides)
    return _school_not_found(higher_ed_school, higher_ed_formation, **overrides)


@pytest.mark.parametrize("way", ["no partner", "not found"])
def test_studies_out_of_the_partners_offer_the_program_to_who_may_join_it(
    client, higher_ed_school, higher_ed_formation, way
):
    _seed_until_studies(client)

    response = _post_step(
        client,
        "studies",
        _studies_out_of_the_partners(higher_ed_school, higher_ed_formation, way),
    )

    content = response.content.decode()
    assert "Votre école ne fait pas encore partie de TechPourToutes" in content
    assert "Mais vous êtes éligible au programme TechPourToutes" in content
    assert 'name="action" value="program"' in content
    # Her studies said all the program needs: the screen asks nothing more.
    assert 'name="school_label"' not in content
    assert 'name="phone"' not in content
    assert not User.objects.exists()


@pytest.mark.parametrize(
    ("civility", "age"),
    [("Monsieur", 20), ("Madame", 26), ("Madame", 14)],
    ids=["a man", "too old", "too young"],
)
def test_studies_out_of_the_partners_are_a_dead_end_for_who_may_not_join_the_program(
    client, higher_ed_school, higher_ed_formation, civility, age
):
    _seed_funnel(
        client, current="studies", email=_EMAIL, identity={**_IDENTITY, "civility": civility}
    )

    response = _post_step(
        client,
        "studies",
        _studies_out_of_the_partners(
            higher_ed_school,
            higher_ed_formation,
            "no partner",
            birth_date=birth_date_for_age(age).isoformat(),
        ),
    )

    content = response.content.decode()
    assert "Votre école ne fait pas encore partie de TechPourToutes" in content
    assert "éligible au programme" not in content
    assert f'href="{reverse("coalition_home")}"' in content
    assert not User.objects.exists()


def test_back_from_studies_out_of_the_partners_returns_to_them_as_she_left_them(
    client, higher_ed_school, higher_ed_formation
):
    _seed_until_studies(client)
    birth_date = birth_date_for_age(20).isoformat()
    content = _post_step(
        client,
        "studies",
        _school_not_found(higher_ed_school, higher_ed_formation, birth_date=birth_date),
    ).content.decode()
    assert 'name="dead_end" value="1"' in content

    response = client.post(FUNNEL_URL, {"action": "back", "dead_end": "1"})

    assert response.context["step"] == "studies"
    assert f'value="{birth_date}"' in response.content.decode()
    assert 'value="29200"' in response.content.decode()


def _reach_the_program(client, higher_ed_school, higher_ed_formation, way="no partner"):
    _seed_until_studies(client)
    _post_step(
        client,
        "studies",
        _studies_out_of_the_partners(higher_ed_school, higher_ed_formation, way),
    )


def test_joining_the_program_signs_her_up_as_a_beneficiary_and_shows_her_code_screen(
    client, higher_ed_school, higher_ed_formation
):
    _reach_the_program(client, higher_ed_school, higher_ed_formation)

    response = _post_step(client, "program")

    beneficiary = User.objects.get(email="lina@example.com")
    assert beneficiary.is_beneficiary
    assert not beneficiary.is_training_ambassador
    assert (beneficiary.first_name, beneficiary.birth_date) == ("Lina", birth_date_for_age(20))
    assert beneficiary.phone == "+33698765432"
    training = beneficiary.training_experiences.get()
    assert (training.level, training.school, training.formation) == (
        Level.BAC_3,
        higher_ed_school,
        higher_ed_formation,
    )
    assert training.start_date == current_school_year_start_date()
    content = response.content.decode()
    assert "Saisis le code reçu par mail" in content
    assert f'hx-post="{reverse("beneficiary_inscription_funnel")}"' in content
    assert "Ton code de connexion à TechPourToutes" in {m.subject for m in mail.outbox}
    assert _funnel(client).answers == {}


def test_joining_the_program_keeps_her_school_not_found_and_its_postal_code(
    client, higher_ed_school, higher_ed_formation
):
    _reach_the_program(client, higher_ed_school, higher_ed_formation, way="not found")

    _post_step(client, "program")

    beneficiary = User.objects.get(email="lina@example.com")
    assert beneficiary.postal_code == "29200"
    training = beneficiary.training_experiences.get()
    assert training.school is None
    assert training.out_of_scope_school_name == "École du bout du monde"


def test_joining_the_program_relays_a_failed_sign_up_and_keeps_her_answers(
    client, higher_ed_school, higher_ed_formation
):
    _reach_the_program(client, higher_ed_school, higher_ed_formation)

    with patch(UPSERT_BENEFICIARY, return_value=_failed("Une erreur est survenue.")):
        response = _post_step(client, "program")

    assert "Une erreur est survenue." in response.content.decode()
    assert "Mais vous êtes éligible au programme TechPourToutes" in response.content.decode()
    assert _funnel(client).answers["birth_date"] == birth_date_for_age(20).isoformat()


def test_joining_the_program_is_refused_to_who_may_not(
    client, higher_ed_school, higher_ed_formation
):
    _not_a_partner(higher_ed_school)
    _seed_funnel(
        client,
        current="studies",
        email=_EMAIL,
        identity={**_IDENTITY, "civility": "Monsieur"},
        studies=_studies(higher_ed_school, higher_ed_formation),
    )

    response = _post_step(client, "program")

    assert "éligible au programme" not in response.content.decode()
    assert not User.objects.exists()


def test_joining_the_program_before_her_studies_goes_back_to_them(client):
    _seed_funnel(client, current="studies", email=_EMAIL, identity=_IDENTITY)

    response = _post_step(client, "program")

    assert response.context["step"] == "studies"
    assert not User.objects.exists()


def test_studies_step_creates_the_training_ambassador_and_shows_the_code_screen(
    client, higher_ed_school, higher_ed_formation
):
    _seed_until_studies(client)

    response = _post_step(client, "studies", _studies(higher_ed_school, higher_ed_formation))

    assert response.context["step"] == "code"
    # Even if she joined the club too, the code screen says « vous » like the screens before:
    # anyone may post any address there, and must not learn whether it is a beneficiary's.
    assert "Saisissez le code reçu par mail" in response.content.decode()
    assert "Un code à 6 chiffres vous a été envoyé" in response.content.decode()
    assert _funnel(client).answers == {}
    ambassador = TrainingAmbassador.objects.get(email="lina@example.com")
    assert ambassador.first_name == "Lina"
    assert ambassador.is_beneficiary
    assert ambassador.training_experiences.get().school == higher_ed_school
    assert "Ton code de connexion à TechPourToutes" in {m.subject for m in mail.outbox}


def test_a_failed_sign_up_is_relayed_and_keeps_her_answers(
    client, higher_ed_school, higher_ed_formation
):
    _seed_until_studies(client)

    with patch(CREATE_TRAINING_AMBASSADOR, return_value=_failed("Une erreur est survenue.")):
        response = _post_step(client, "studies", _studies(higher_ed_school, higher_ed_formation))

    assert response.context["step"] == "studies"
    assert "Une erreur est survenue." in response.content.decode()
    assert _funnel(client).answers["email"] == "lina@example.com"


def test_a_screen_sent_without_an_earlier_one_goes_back_to_the_first_missing_with_a_message(
    client, higher_ed_school, higher_ed_formation
):
    _seed_funnel(client, current="studies", email=_EMAIL)

    response = _post_step(client, "studies", _studies(higher_ed_school, higher_ed_formation))

    assert response.context["step"] == "identity"
    assert "Votre inscription a expiré" in response.content.decode()
    assert not User.objects.exists()


def test_back_step_returns_the_previous_step_prefilled(client):
    _seed_until_studies(client)

    response = client.post(FUNNEL_URL, {"action": "back"})

    assert response.context["step"] == "identity"
    assert "Lina" in response.content.decode()


# ------------------- login code -------------------


def test_a_valid_code_logs_in_and_welcomes_her_to_the_coalition(client, training_ambassador):
    response = client.post(
        FUNNEL_URL,
        {
            "action": "code",
            "email": training_ambassador.email,
            "code": training_ambassador.issue_login_code(),
        },
    )

    assert response["HX-Redirect"] == reverse("show_account")
    assert client.session.get("_auth_user_id") == str(training_ambassador.pk)
    account = client.get(reverse("show_account")).content.decode()
    assert "Bienvenue dans la coalition" in account
    assert "Nous prendrons contact avec vous sous 48&nbsp;heures" in account


def test_an_invalid_code_stays_on_the_code_screen(client, training_ambassador):
    response = client.post(
        FUNNEL_URL, {"action": "code", "email": training_ambassador.email, "code": "000000"}
    )

    assert response.context["step"] == "code"
    assert "Code invalide" in response.content.decode()
    assert "Saisissez le code reçu par mail" in response.content.decode()
    assert "_auth_user_id" not in client.session


def test_resend_mails_a_new_login_code(client, training_ambassador):
    response = client.post(FUNNEL_URL, {"action": "resend", "email": training_ambassador.email})

    assert response.context["step"] == "code"
    assert "Un nouveau code vous a été envoyé par mail." in response.content.decode()
    assert [m.to for m in mail.outbox] == [[training_ambassador.email]]


@pytest.mark.parametrize("action", ["resend", "code"])
def test_the_code_screen_never_tells_the_role_of_an_address(client, training_ambassador, action):
    """Anyone may post any address: the screen must not tell whether it is a beneficiary's."""
    training_ambassador.is_beneficiary = True
    training_ambassador.save()

    response = client.post(
        FUNNEL_URL, {"action": action, "email": training_ambassador.email, "code": "000000"}
    )

    content = response.content.decode()
    assert "Saisissez le code reçu par mail" in content
    assert "t&#x27;a été envoyé" not in content


# ------------------- event registration -------------------


@pytest.fixture
def targeted_salon(pro):
    salon = build_event(
        pro,
        status=Event.Status.APPROVED,
        audience=Event.Audience.TARGETED,
        target_roles=[Event.TargetRole.PENDING_TRAINING_AMBASSADOR],
    )
    salon.save()
    return salon


def test_new_training_ambassador_inscription_funnel_records_the_event_she_registers_for(
    client, targeted_salon
):
    client.get(NEW_FUNNEL_URL, {"registered_event": str(targeted_salon.pk)})

    assert _funnel(client).answers["registered_event"] == str(targeted_salon.pk)


def test_an_existing_email_hands_the_registered_event_over_to_the_login(
    client, pro, targeted_salon
):
    client.get(NEW_FUNNEL_URL, {"registered_event": str(targeted_salon.pk)})

    response = _post_step(client, "email", {"email": pro.email})

    assert f"registered_event={targeted_salon.pk}" in response["HX-Redirect"]


def test_the_code_screen_carries_the_registered_event(
    client, higher_ed_school, higher_ed_formation, targeted_salon
):
    client.get(NEW_FUNNEL_URL, {"registered_event": str(targeted_salon.pk)})
    _seed_until_studies(client)

    response = _post_step(client, "studies", _studies(higher_ed_school, higher_ed_formation))

    assert f'name="registered_event" value="{targeted_salon.pk}"' in response.content.decode()


def test_a_valid_code_confirms_the_registration_she_signed_up_for(
    client, training_ambassador, targeted_salon
):
    training_ambassador.training_ambassador_status = (
        TrainingAmbassador.TrainingAmbassadorStatus.PENDING
    )
    training_ambassador.save()

    client.post(
        FUNNEL_URL,
        {
            "action": "code",
            "email": training_ambassador.email,
            "code": training_ambassador.issue_login_code(),
            "registered_event": str(targeted_salon.pk),
        },
    )

    content = client.get(reverse("show_account")).content.decode()
    assert "Bienvenue dans la coalition" in content
    assert "Votre inscription à «&nbsp;Portes ouvertes&nbsp;» est bien enregistrée" in content
    assert list(targeted_salon.registrations.values_list("user", flat=True)) == [
        training_ambassador.pk
    ]


def test_joining_the_program_carries_the_registered_event_onto_her_code_screen(
    client, higher_ed_school, higher_ed_formation, targeted_salon
):
    client.get(NEW_FUNNEL_URL, {"registered_event": str(targeted_salon.pk)})
    _reach_the_program(client, higher_ed_school, higher_ed_formation)

    response = _post_step(client, "program")

    assert f'name="registered_event" value="{targeted_salon.pk}"' in response.content.decode()
