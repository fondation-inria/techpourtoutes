import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from techpourtoutes.models import Level, TrainingExperience, User
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
)

pytestmark = pytest.mark.django_db

NEW_URL = "/devenir-ambassadrice/"
CREATE_URL = "/devenir-ambassadrice/enregistrer/"
_NOT_A_PARTNER = (
    "L'ambassadorat étudiant est réservé aux étudiantes du supérieur d'un établissement "
    "partenaire."
)


@pytest.fixture
def partner_school_student(beneficiary, higher_ed_school, higher_ed_formation):
    TrainingExperience.objects.create(
        user=beneficiary,
        school=higher_ed_school,
        formation=higher_ed_formation,
        level=Level.BAC_3,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )
    return beneficiary


def _messages(response):
    return [str(message) for message in get_messages(response.wsgi_request)]


def test_new_training_ambassador_role_asks_a_student_of_a_partner_school_her_phone(
    client, partner_school_student
):
    client.force_login(partner_school_student)

    response = client.get(NEW_URL)

    content = response.content.decode()
    assert response.status_code == 200
    assert "Veux-tu devenir ambassadrice" in content
    assert 'value="06 12 34 56 78"' in content
    assert "Deviens le contact étudiant de référence" in content
    assert "Devenir ambassadrice" in content


def test_new_training_ambassador_role_sends_a_beneficiary_of_another_school_back(
    client, beneficiary
):
    client.force_login(beneficiary)

    response = client.get(NEW_URL)

    assert response["Location"] == reverse("show_account")
    assert _messages(response) == [_NOT_A_PARTNER]


@pytest.fixture
def beneficiary_training_ambassador(partner_school_student):
    partner_school_student.is_training_ambassador = True
    partner_school_student.save()
    return partner_school_student


# The login sends here every account that typed its address in the ambassadors' funnel: each is
# told why the screen is not for her.
@pytest.mark.parametrize(
    ("user", "reason"),
    [
        (
            "pro",
            "L'ambassadorat étudiant est réservé aux étudiantes. Vous êtes inscrite sur "
            "TechPourToutes en tant que professionnelle.",
        ),
        ("training_ambassador", "Vous êtes déjà ambassadrice étudiante."),
        ("beneficiary_training_ambassador", "Tu es déjà ambassadrice étudiante."),
    ],
)
def test_new_training_ambassador_role_sends_anyone_else_back_with_why(
    client, request, user, reason
):
    client.force_login(request.getfixturevalue(user))

    response = client.get(NEW_URL)

    assert response["Location"] == reverse("show_account")
    assert _messages(response) == [reason]


def test_create_training_ambassador_role_makes_her_a_training_ambassador(
    client, partner_school_student
):
    client.force_login(partner_school_student)

    response = client.post(CREATE_URL, {"phone": "0698765432"})

    assert response["HX-Redirect"] == reverse("show_account")
    ambassador = User.objects.get(pk=partner_school_student.pk)
    assert ambassador.is_training_ambassador
    assert ambassador.phone == "+33698765432"
    account = client.get(reverse("show_account")).content.decode()
    assert "Bienvenue dans la coalition" in account
    assert "Nous prendrons contact avec toi sous 48&nbsp;heures" in account


def test_create_training_ambassador_role_with_an_invalid_phone_stays_on_the_screen(
    client, partner_school_student
):
    client.force_login(partner_school_student)

    response = client.post(CREATE_URL, {"phone": "pas un numéro"})

    assert 'id="funnel-step"' in response.content.decode()
    assert "Le numéro de téléphone saisi est invalide" in response.content.decode()
    assert not User.objects.get(pk=partner_school_student.pk).is_training_ambassador


def test_create_training_ambassador_role_sends_a_beneficiary_of_another_school_back(
    client, beneficiary
):
    client.force_login(beneficiary)

    response = client.post(CREATE_URL, {"phone": ""})

    assert response["HX-Redirect"] == reverse("show_account")
    assert _messages(response) == [_NOT_A_PARTNER]
    assert not User.objects.get(pk=beneficiary.pk).is_training_ambassador
