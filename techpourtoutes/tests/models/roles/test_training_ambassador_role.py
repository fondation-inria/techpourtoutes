from datetime import date

import pytest

from techpourtoutes.models import Level, TrainingExperience, User
from techpourtoutes.utils.school_year import current_school_year_start_date

pytestmark = pytest.mark.django_db


def test_a_training_ambassador_without_a_birth_date_must_complete_her_profile(training_ambassador):
    assert training_ambassador.must_complete_her_profile


def test_a_training_ambassador_with_a_birth_date_has_nothing_to_complete(training_ambassador):
    training_ambassador.birth_date = date(2004, 5, 2)
    assert not training_ambassador.must_complete_her_profile


def test_a_pro_without_a_birth_date_has_nothing_to_complete(pro):
    assert not pro.must_complete_her_profile


def _train(user, school, start_date, level=Level.BAC_3):
    return TrainingExperience.objects.create(
        user=user,
        school=school,
        level=level,
        out_of_scope_formation_name="Licence informatique",
        start_date=start_date,
        end_date=start_date.replace(year=start_date.year + 1, month=8, day=31),
    )


def test_a_beneficiary_studying_this_year_at_a_partner_school_may_become_a_training_ambassador(
    beneficiary, higher_ed_school
):
    training = _train(beneficiary, higher_ed_school, current_school_year_start_date())

    assert beneficiary.may_become_training_ambassador
    assert beneficiary.partner_school_training == training


def test_a_beneficiary_who_studied_at_a_partner_school_in_the_past_may_not(
    beneficiary, higher_ed_school
):
    _train(beneficiary, higher_ed_school, date(2019, 9, 1))

    assert not beneficiary.may_become_training_ambassador


def test_a_pupil_of_a_partner_school_may_not(beneficiary, higher_ed_school):
    _train(beneficiary, higher_ed_school, current_school_year_start_date(), Level.TERMINALE)

    assert not beneficiary.may_become_training_ambassador


def test_a_beneficiary_studying_this_year_elsewhere_may_not(beneficiary, school):
    _train(beneficiary, school, current_school_year_start_date())

    assert not beneficiary.may_become_training_ambassador


@pytest.mark.parametrize(
    "status", [User.TrainingAmbassadorStatus.PENDING, User.TrainingAmbassadorStatus.APPROVED]
)
def test_a_training_ambassador_may_not_become_one_again(beneficiary, higher_ed_school, status):
    _train(beneficiary, higher_ed_school, current_school_year_start_date())
    beneficiary.is_training_ambassador = True
    beneficiary.training_ambassador_status = status

    assert not beneficiary.may_become_training_ambassador


def test_a_student_whose_request_was_rejected_may_apply_again(beneficiary, higher_ed_school):
    _train(beneficiary, higher_ed_school, current_school_year_start_date())
    beneficiary.is_training_ambassador = True
    beneficiary.training_ambassador_status = User.TrainingAmbassadorStatus.REJECTED

    assert beneficiary.may_become_training_ambassador


def test_a_student_whose_request_was_rejected_still_needs_a_partner_school(beneficiary):
    beneficiary.is_training_ambassador = True
    beneficiary.training_ambassador_status = User.TrainingAmbassadorStatus.REJECTED

    assert not beneficiary.may_become_training_ambassador


@pytest.mark.parametrize(
    "status, approved",
    [
        (User.TrainingAmbassadorStatus.PENDING, False),
        (User.TrainingAmbassadorStatus.APPROVED, True),
        (User.TrainingAmbassadorStatus.REJECTED, False),
    ],
)
def test_only_a_training_ambassador_the_team_approved_is_an_approved_one(
    training_ambassador, status, approved
):
    training_ambassador.training_ambassador_status = status

    assert training_ambassador.is_approved_training_ambassador is approved


def test_an_approved_status_makes_no_training_ambassador_of_whoever_lost_the_role(
    training_ambassador,
):
    training_ambassador.is_training_ambassador = False

    assert not training_ambassador.is_approved_training_ambassador


def test_a_pro_studying_at_a_partner_school_may_not(pro, higher_ed_school):
    _train(pro, higher_ed_school, current_school_year_start_date())

    assert not pro.may_become_training_ambassador


def test_a_student_of_a_partner_school_need_not_be_a_beneficiary(higher_ed_school):
    student = User(
        username="lina@example.com", email="lina@example.com", first_name="Lina", last_name="Roux"
    )
    student.set_unusable_password()
    student.save()
    _train(student, higher_ed_school, current_school_year_start_date())

    assert student.may_become_training_ambassador


def test_a_beneficiary_who_is_a_pro_too_may_not(beneficiary, higher_ed_school):
    _train(beneficiary, higher_ed_school, current_school_year_start_date())
    beneficiary.is_pro = True

    assert not beneficiary.may_become_training_ambassador
