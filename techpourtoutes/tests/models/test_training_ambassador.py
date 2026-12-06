from datetime import date

import pytest

from techpourtoutes.models import Pro, TrainingAmbassador, User

pytestmark = pytest.mark.django_db


def test_a_training_ambassador_is_a_passwordless_account_flagged_as_such(training_ambassador):
    account = User.objects.get(pk=training_ambassador.pk)

    assert account.is_training_ambassador
    assert not account.is_pro
    assert not account.has_usable_password()


def test_a_training_ambassador_is_a_coalition_member(training_ambassador):
    assert training_ambassador.is_coalition_member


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


def test_a_training_ambassador_has_no_default_event_organizer(training_ambassador):
    assert training_ambassador.default_event_organizer == ""


def test_a_training_ambassador_without_a_birth_date_must_complete_her_profile(training_ambassador):
    assert training_ambassador.must_complete_her_profile


def test_a_training_ambassador_with_a_birth_date_has_nothing_to_complete(training_ambassador):
    training_ambassador.birth_date = date(2004, 5, 2)
    assert not training_ambassador.must_complete_her_profile


def test_a_pro_without_a_birth_date_has_nothing_to_complete(pro):
    assert not pro.must_complete_her_profile
