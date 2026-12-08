from datetime import date

import pytest

from techpourtoutes.models import Level, Pro, TrainingAmbassador, TrainingExperience, User
from techpourtoutes.utils.school_year import current_school_year_start_date

pytestmark = pytest.mark.django_db


def test_a_training_ambassador_is_a_passwordless_account_flagged_as_such(training_ambassador):
    account = User.objects.get(pk=training_ambassador.pk)

    assert account.is_training_ambassador
    assert not account.is_pro
    assert not account.has_usable_password()


def test_objects_holds_the_active_training_ambassadors_only(training_ambassador, pro):
    deactivated = TrainingAmbassador(
        username="zoe@example.com", email="zoe@example.com", first_name="Zoé", last_name="Roux"
    )
    deactivated.save()
    deactivated.soft_delete()

    assert list(TrainingAmbassador.objects.all()) == [training_ambassador]
    assert set(TrainingAmbassador.all_objects.all()) == {training_ambassador, deactivated}


def test_a_training_ambassador_is_no_pro(training_ambassador):
    assert not Pro.objects.filter(pk=training_ambassador.pk).exists()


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


def test_a_training_ambassador_may_not_become_one_again(beneficiary, higher_ed_school):
    _train(beneficiary, higher_ed_school, current_school_year_start_date())
    beneficiary.is_training_ambassador = True

    assert not beneficiary.may_become_training_ambassador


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
