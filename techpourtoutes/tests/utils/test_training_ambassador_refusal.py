import pytest

from techpourtoutes.models import Level, TrainingExperience, User
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
)
from techpourtoutes.utils.training_ambassador_refusal import refusal_reason

pytestmark = pytest.mark.django_db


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


def test_a_student_of_a_partner_school_has_no_reason_to_be_refused(partner_school_student):
    assert refusal_reason(partner_school_student) == ""


def test_a_beneficiary_of_another_school_is_told_it_is_for_partner_schools(beneficiary):
    assert "d'un établissement partenaire" in refusal_reason(beneficiary)


def test_a_pro_is_told_it_is_for_students(pro):
    assert "en tant que professionnelle" in refusal_reason(pro)


def test_a_training_ambassador_is_told_she_already_is_one(training_ambassador):
    assert refusal_reason(training_ambassador) == "Vous êtes déjà ambassadrice étudiante."


def test_a_beneficiary_already_an_ambassador_is_told_so_with_tu(partner_school_student):
    partner_school_student.is_training_ambassador = True
    partner_school_student.training_ambassador_status = User.TrainingAmbassadorStatus.APPROVED

    assert refusal_reason(partner_school_student) == "Tu es déjà ambassadrice étudiante."


def test_a_training_ambassador_awaiting_the_team_is_told_her_request_is_being_reviewed(
    training_ambassador,
):
    training_ambassador.training_ambassador_status = User.TrainingAmbassadorStatus.PENDING

    assert refusal_reason(training_ambassador) == (
        "Votre candidature pour devenir ambassadrice étudiante est en cours d'examen."
    )


def test_a_beneficiary_awaiting_the_team_is_told_so_with_tu(partner_school_student):
    partner_school_student.is_training_ambassador = True
    partner_school_student.training_ambassador_status = User.TrainingAmbassadorStatus.PENDING

    assert refusal_reason(partner_school_student) == (
        "Ta candidature pour devenir ambassadrice étudiante est en cours d'examen."
    )


def test_a_rejected_student_of_a_partner_school_may_apply_again(partner_school_student):
    partner_school_student.is_training_ambassador = True
    partner_school_student.training_ambassador_status = User.TrainingAmbassadorStatus.REJECTED

    assert refusal_reason(partner_school_student) == ""


def test_a_rejected_ambassador_who_is_no_beneficiary_may_apply_again_from_a_partner_school(
    training_ambassador, higher_ed_school, higher_ed_formation
):
    training_ambassador.training_ambassador_status = User.TrainingAmbassadorStatus.REJECTED
    TrainingExperience.objects.create(
        user=training_ambassador,
        school=higher_ed_school,
        formation=higher_ed_formation,
        level=Level.BAC_5,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )

    assert refusal_reason(training_ambassador) == ""


def test_a_rejected_ambassador_no_longer_at_a_partner_school_is_told_it_is_for_them(
    training_ambassador,
):
    training_ambassador.training_ambassador_status = User.TrainingAmbassadorStatus.REJECTED

    assert "d'un établissement partenaire" in refusal_reason(training_ambassador)
