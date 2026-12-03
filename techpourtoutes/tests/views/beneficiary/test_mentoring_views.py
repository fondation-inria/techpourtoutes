from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from django.urls import reverse

from techpourtoutes.models import LegalRepresentativeAuthorization, Level, TrainingExperience
from techpourtoutes.tests.birth_dates import birth_date_for_age

ADD_MENTORING_URL = "/devenir-mentoree/"


@pytest.mark.django_db
def test_mentoring_funnel_requires_login(client):
    response = client.get(ADD_MENTORING_URL)

    assert response.status_code == 302
    assert reverse("login_request") in response["Location"]


@pytest.mark.django_db
def test_mentoring_funnel_redirects_non_beneficiary_with_error(client, pro):
    client.force_login(pro.user)

    response = client.get(ADD_MENTORING_URL, follow=True)

    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("show_account")
    messages_list = [str(m) for m in response.context["messages"]]
    assert any("réservée aux bénéficiaires" in m for m in messages_list)


@pytest.mark.django_db
def test_mentoring_funnel_redirects_when_already_registered(client, beneficiary):
    beneficiary.user.jobirl_user_id = 42
    beneficiary.save()
    client.force_login(beneficiary.user)

    response = client.get(ADD_MENTORING_URL, follow=True)

    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("show_account")


@pytest.mark.django_db
def test_mentoring_funnel_get_renders_form_for_adult(client, beneficiary, beneficiary_experience):
    client.force_login(beneficiary.user)

    response = client.get(ADD_MENTORING_URL)

    assert response.status_code == 200
    assert response.context["is_minor"] is False
    assert "responsable légale" not in response.content.decode()
    assert "code postal" not in response.content.decode()


@pytest.mark.django_db
def test_mentoring_funnel_get_renders_form_for_minor(client, beneficiary, beneficiary_experience):
    beneficiary.birth_date = birth_date_for_age(16)
    beneficiary.save()
    client.force_login(beneficiary.user)

    response = client.get(ADD_MENTORING_URL)

    assert response.status_code == 200
    assert response.context["is_minor"] is True
    assert "responsable légale" in response.content.decode()


@pytest.mark.django_db
def test_mentoring_funnel_post_valid_adult_signs_up_and_redirects(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary.user)
    instance = MagicMock(success=True, failure=False, errors=[])

    with patch(
        "techpourtoutes.services.beneficiary.sign_up_for_mentoring.CreateMentoree",
        return_value=instance,
    ):
        response = client.post(
            ADD_MENTORING_URL, {"action": "mentoring_signup", "phone": "0612345678"}
        )

    assert response["HX-Redirect"] == reverse("show_account")
    beneficiary.refresh_from_db()
    assert beneficiary.user.phone == "+33612345678"


@pytest.mark.django_db
def test_mentoring_funnel_post_missing_legal_representative_fields_for_minor(
    client, beneficiary, beneficiary_experience
):
    beneficiary.birth_date = birth_date_for_age(16)
    beneficiary.save()
    client.force_login(beneficiary.user)

    response = client.post(
        ADD_MENTORING_URL, {"action": "mentoring_signup", "phone": "0612345678"}
    )

    assert response.status_code == 200
    assert "Ce champ est obligatoire." in response.content.decode()
    assert not LegalRepresentativeAuthorization.objects.exists()


@pytest.fixture
def out_of_scope_experience(beneficiary, formation):
    return TrainingExperience.objects.create(
        user=beneficiary.user,
        out_of_scope_school_name="Lycée du bout du monde",
        formation=formation,
        level=Level.TERMINALE,
        start_date=date(2023, 9, 1),
        end_date=date(2024, 8, 31),
    )


@pytest.mark.django_db
def test_mentoring_funnel_asks_her_postal_code_when_her_school_is_not_in_the_catalogue(
    client, beneficiary, out_of_scope_experience
):
    client.force_login(beneficiary.user)

    response = client.get(ADD_MENTORING_URL)

    assert "Ton code postal*" in response.content.decode()


@pytest.mark.django_db
def test_mentoring_funnel_does_not_ask_a_postal_code_she_already_gave(
    client, beneficiary, out_of_scope_experience
):
    beneficiary.user.postal_code = "29200"
    beneficiary.save()
    client.force_login(beneficiary.user)

    response = client.get(ADD_MENTORING_URL)

    assert "code postal" not in response.content.decode()


@pytest.mark.django_db
def test_mentoring_funnel_post_without_the_postal_code_it_asks_stays_put(
    client, beneficiary, out_of_scope_experience
):
    client.force_login(beneficiary.user)

    with patch(
        "techpourtoutes.services.beneficiary.sign_up_for_mentoring.CreateMentoree"
    ) as create_mentoree:
        response = client.post(
            ADD_MENTORING_URL, {"action": "mentoring_signup", "phone": "0612345678"}
        )

    assert response.status_code == 200
    assert "Indique ton code postal." in response.content.decode()
    create_mentoree.assert_not_called()


@pytest.mark.django_db
def test_mentoring_funnel_post_saves_the_postal_code_it_asks(
    client, beneficiary, out_of_scope_experience
):
    client.force_login(beneficiary.user)
    instance = MagicMock(success=True, failure=False, errors=[])

    with patch(
        "techpourtoutes.services.beneficiary.sign_up_for_mentoring.CreateMentoree",
        return_value=instance,
    ):
        response = client.post(
            ADD_MENTORING_URL,
            {"action": "mentoring_signup", "phone": "0612345678", "postal_code": "29200"},
        )

    assert response["HX-Redirect"] == reverse("show_account")
    beneficiary.refresh_from_db()
    assert beneficiary.user.postal_code == "29200"


@pytest.mark.django_db
def test_mentoring_funnel_post_service_failure_shows_error(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary.user)
    refused = MagicMock(
        success=False,
        failure=True,
        errors=["EMAIL ALREADY EXISTS"],
        failed_with_transient_error=False,
    )

    with patch(
        "techpourtoutes.services.beneficiary.sign_up_for_mentoring.CreateMentoree",
        return_value=refused,
    ):
        response = client.post(
            ADD_MENTORING_URL, {"action": "mentoring_signup", "phone": "0612345678"}
        )

    assert response.status_code == 200
    assert "EMAIL ALREADY EXISTS" in response.content.decode()
    beneficiary.refresh_from_db()
    assert beneficiary.user.jobirl_user_id is None


def _parcours_post(school, formation):
    return {
        "action": "training_experience",
        "study_status": "high_school",
        "level": "terminale",
        "school_id": str(school.pk),
        "school_label": school.location_label,
        "formation_id": str(formation.pk),
        "formation_label": formation.name,
    }


@pytest.mark.django_db
def test_mentoring_funnel_starts_on_the_study_status_when_the_account_has_no_parcours(
    client, beneficiary
):
    client.force_login(beneficiary.user)

    response = client.get(ADD_MENTORING_URL)

    assert response.context["step"] == "study_status"
    assert "Où en es-tu dans tes études ?" in response.content.decode()


@pytest.mark.django_db
def test_mentoring_funnel_starts_on_the_signup_when_the_account_has_a_parcours(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary.user)

    response = client.get(ADD_MENTORING_URL)

    assert response.context["step"] == "mentoring_signup"
    assert "Où en es-tu dans tes études ?" not in response.content.decode()


@pytest.mark.django_db
def test_mentoring_funnel_study_status_step_advances_to_the_parcours(client, beneficiary):
    client.force_login(beneficiary.user)

    response = client.post(
        ADD_MENTORING_URL, {"action": "study_status", "study_status": "high_school"}
    )

    assert response.context["step"] == "training_experience"
    assert "En quelle classe es-tu ?" in response.content.decode()


@pytest.mark.django_db
def test_mentoring_funnel_study_status_step_without_an_answer_stays_put(client, beneficiary):
    client.force_login(beneficiary.user)

    response = client.post(ADD_MENTORING_URL, {"action": "study_status"})

    assert response.context["step"] == "study_status"
    assert response.context["form"].errors["study_status"]


@pytest.mark.django_db
def test_mentoring_funnel_parcours_step_with_an_incomplete_answer_stays_put(
    client, beneficiary, school, formation
):
    client.force_login(beneficiary.user)
    payload = _parcours_post(school, formation)
    del payload["school_id"]
    del payload["school_label"]

    response = client.post(ADD_MENTORING_URL, payload)

    assert response.context["step"] == "training_experience"
    assert response.context["form"].errors
    assert not beneficiary.user.training_experiences.exists()


@pytest.mark.django_db
def test_mentoring_funnel_parcours_step_saves_it_and_advances_to_the_signup(
    client, beneficiary, school, formation
):
    client.force_login(beneficiary.user)

    response = client.post(ADD_MENTORING_URL, _parcours_post(school, formation))

    assert response.context["step"] == "mentoring_signup"
    experience = beneficiary.user.training_experiences.get()
    assert experience.school == school
    assert experience.formation == formation
    assert experience.level == Level.TERMINALE


@pytest.mark.django_db
def test_mentoring_funnel_parcours_step_saves_the_postal_code_of_a_missing_school(
    client, beneficiary, school, formation
):
    client.force_login(beneficiary.user)
    payload = {
        **_parcours_post(school, formation),
        "school_id": "",
        "school_label": "Lycée du bout du monde",
        "school_not_found": "on",
        "postal_code": "29200",
    }

    response = client.post(ADD_MENTORING_URL, payload)

    assert response.context["step"] == "mentoring_signup"
    beneficiary.refresh_from_db()
    assert beneficiary.user.postal_code == "29200"


@pytest.mark.django_db
def test_mentoring_funnel_parcours_step_with_a_forged_study_status_returns_to_the_question(
    client, beneficiary, school, formation
):
    client.force_login(beneficiary.user)

    response = client.post(
        ADD_MENTORING_URL, {**_parcours_post(school, formation), "study_status": "whatever"}
    )

    assert response.context["step"] == "study_status"
    assert not beneficiary.user.training_experiences.exists()
