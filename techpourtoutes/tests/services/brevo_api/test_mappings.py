from datetime import date
from types import SimpleNamespace

import pytest
from brevo.types.get_contact_details_attributes import GetContactDetailsAttributes
from django.test import override_settings
from phonenumber_field.phonenumber import PhoneNumber

from techpourtoutes.models import Beneficiary, Pro, User
from techpourtoutes.services.brevo_api.mappings import (
    _serialize,
    brevo_attributes_for,
    brevo_attributes_for_manifeste_signatory,
    brevo_list_ids_for,
    brevo_list_ids_left_by,
    with_unmanaged_types,
)


@pytest.mark.django_db
def test_brevo_attributes_for_pro_returns_mapped_attributes(pro):
    pro.structure_type = "company"

    assert brevo_attributes_for(pro) == {
        "EMAIL": "alice@example.com",
        "PRENOM": "Alice",
        "NOM": "Martin",
        "SMS": "+33612345678",
        "TELEPHONE_RAW_NUMBER": "0033612345678",
        "CIVILITE": ["Madame"],
        "JOB_TITLE": "Chercheuse",
        "STRUCTURE_TYPE": ["Entreprise"],
        "NOM_DE_LA_STRUCTURE": "Inria",
        "CODE_POSTAL": "75001",
        "ENGAGEMENTS": [],
        "DATE_DE_NAISSANCE": None,
        "TYPES_DE_CONTACT": ["Coalition TPT"],
    }


@pytest.mark.django_db
def test_brevo_attributes_for_pro_without_a_structure_type_sends_an_empty_choice(pro):
    assert brevo_attributes_for(pro)["STRUCTURE_TYPE"] == []


@pytest.mark.django_db
def test_brevo_attributes_for_bare_user_returns_none(db):
    user = User.objects.create_user(
        username="bare@example.com",
        email="bare@example.com",
        first_name="Bare",
        last_name="User",
    )

    assert brevo_attributes_for(user) is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role, list_id", [("pro", 42), ("beneficiary", 43), ("training_ambassador", 77)]
)
def test_brevo_list_ids_for_an_account_with_one_role_are_its_list(request, role, list_id):
    assert brevo_list_ids_for(request.getfixturevalue(role)) == {list_id}


@pytest.mark.django_db
def test_brevo_list_ids_for_bare_user_are_none(db):
    user = User.objects.create_user(
        username="bare@example.com",
        email="bare@example.com",
        first_name="Bare",
        last_name="User",
    )

    assert brevo_list_ids_for(user) == set()


@pytest.mark.django_db
def test_brevo_attributes_for_beneficiary_includes_phone_numbers():
    beneficiary = Beneficiary(
        username="lea@example.com",
        email="lea@example.com",
        first_name="Léa",
        last_name="Petit",
        phone="0612345678",
    )
    beneficiary.save()

    attrs = brevo_attributes_for(beneficiary)

    assert attrs["SMS"] == "+33612345678"
    assert attrs["TELEPHONE_RAW_NUMBER"] == "0033612345678"


@pytest.mark.django_db
def test_brevo_attributes_omits_phone_numbers_when_phone_is_blank():
    beneficiary = Beneficiary(
        username="lea@example.com",
        email="lea@example.com",
        first_name="Léa",
        last_name="Petit",
    )
    beneficiary.save()

    attrs = brevo_attributes_for(beneficiary)

    assert "SMS" not in attrs
    assert "TELEPHONE_RAW_NUMBER" not in attrs


@pytest.mark.django_db
def test_brevo_attributes_engagements_are_translated_to_labels(pro):
    pro.engagements = [Pro.Engagement.MENTOR, Pro.Engagement.WORKSHOPS]
    pro.save()

    assert brevo_attributes_for(pro)["ENGAGEMENTS"] == ["mentorer", "organiser un atelier"]


def test_serialize_phone_returns_e164():
    phone = PhoneNumber.from_string("0612345678", region="FR")

    assert _serialize(phone) == "+33612345678"


def test_serialize_date_returns_iso():
    assert _serialize(date(2026, 5, 26)) == "2026-05-26"


def test_serialize_none_returns_none():
    assert _serialize(None) is None


def test_serialize_passthrough_for_str_int_bool():
    assert _serialize("hello") == "hello"
    assert _serialize(42) == 42
    assert _serialize(True) is True


@pytest.mark.django_db
def test_brevo_attributes_for_training_ambassador_name_her_and_her_birth_date(
    training_ambassador,
):
    training_ambassador.birth_date = date(2004, 5, 2)

    assert brevo_attributes_for(training_ambassador) == {
        "EMAIL": "lina@example.com",
        "PRENOM": "Lina",
        "NOM": "Bernard",
        "CIVILITE": ["Madame"],
        "JOB_TITLE": "",
        "STRUCTURE_TYPE": [],
        "NOM_DE_LA_STRUCTURE": "",
        "CODE_POSTAL": "",
        "ENGAGEMENTS": [],
        "DATE_DE_NAISSANCE": "2004-05-02",
        "TYPES_DE_CONTACT": ["Ambassadrice TPT"],
    }


@pytest.mark.django_db
def test_brevo_attributes_are_the_same_whatever_her_role(pro, beneficiary, training_ambassador):
    assert (
        brevo_attributes_for(pro).keys() - {"SMS", "TELEPHONE_RAW_NUMBER"}
        == brevo_attributes_for(beneficiary).keys() - {"SMS", "TELEPHONE_RAW_NUMBER"}
        == brevo_attributes_for(training_ambassador).keys()
    )


@pytest.mark.django_db
@override_settings(
    BREVO_PRO_LIST_ID=42, BREVO_BENEFICIARY_LIST_ID=43, BREVO_TRAINING_AMBASSADOR_LIST_ID=77
)
def test_brevo_list_ids_left_by_are_those_of_the_roles_she_does_not_hold(training_ambassador):
    assert brevo_list_ids_left_by(training_ambassador) == {42, 43}


@pytest.mark.django_db
@override_settings(
    BREVO_PRO_LIST_ID=42, BREVO_BENEFICIARY_LIST_ID=43, BREVO_TRAINING_AMBASSADOR_LIST_ID=77
)
@pytest.mark.parametrize(
    "status", [User.TrainingAmbassadorStatus.PENDING, User.TrainingAmbassadorStatus.REJECTED]
)
def test_a_training_ambassador_the_team_has_not_approved_is_in_none_of_its_lists(
    ambassador_and_beneficiary, status
):
    ambassador_and_beneficiary.training_ambassador_status = status

    assert brevo_list_ids_for(ambassador_and_beneficiary) == {43}
    assert brevo_list_ids_left_by(ambassador_and_beneficiary) == {42, 77}
    assert brevo_attributes_for(ambassador_and_beneficiary)["TYPES_DE_CONTACT"] == [
        "Bénéficiaire TPT"
    ]


@pytest.fixture
def ambassador_and_beneficiary(training_ambassador):
    training_ambassador.is_beneficiary = True
    training_ambassador.birth_date = date(2004, 5, 2)
    training_ambassador.save()
    return training_ambassador


@pytest.mark.django_db
@override_settings(
    BREVO_PRO_LIST_ID=42, BREVO_BENEFICIARY_LIST_ID=43, BREVO_TRAINING_AMBASSADOR_LIST_ID=77
)
def test_brevo_list_ids_for_an_account_with_two_roles_are_both_lists(ambassador_and_beneficiary):
    assert brevo_list_ids_for(ambassador_and_beneficiary) == {43, 77}
    assert brevo_list_ids_left_by(ambassador_and_beneficiary) == {42}


@pytest.mark.django_db
def test_brevo_attributes_for_an_account_with_two_roles_join_those_of_both(
    ambassador_and_beneficiary,
):
    attributes = brevo_attributes_for(ambassador_and_beneficiary)

    assert attributes["DATE_DE_NAISSANCE"] == "2004-05-02"
    assert attributes["TYPES_DE_CONTACT"] == ["Ambassadrice TPT", "Bénéficiaire TPT"]


@pytest.mark.django_db
def test_brevo_attributes_for_an_account_say_she_signed_the_manifeste(beneficiary, sign_manifeste):
    sign_manifeste(beneficiary.email)

    assert brevo_attributes_for(beneficiary)["TYPES_DE_CONTACT"] == [
        "Bénéficiaire TPT",
        "Signataire manifeste",
    ]


def _signatory_types(email):
    attributes = brevo_attributes_for_manifeste_signatory(
        first_name="Jade", last_name="Petit", email=email, structure_name="Lycée"
    )
    return attributes["TYPES_DE_CONTACT"]


@pytest.mark.django_db
def test_brevo_attributes_for_a_manifeste_signatory_keep_the_roles_of_her_account(
    ambassador_and_beneficiary,
):
    assert _signatory_types(ambassador_and_beneficiary.email) == [
        "Ambassadrice TPT",
        "Bénéficiaire TPT",
        "Signataire manifeste",
    ]


@pytest.mark.parametrize(
    "on_file", [["Partenaire TpT", "Coalition TPT"], "Partenaire TpT, Coalition TPT"]
)
def test_with_unmanaged_types_keeps_those_the_team_set_by_hand(on_file):
    """« Coalition TPT » is the app's to give, and to take back."""
    contact = SimpleNamespace(attributes=GetContactDetailsAttributes(TYPES_DE_CONTACT=on_file))

    attributes = with_unmanaged_types(
        {"PRENOM": "Jade", "TYPES_DE_CONTACT": ["Bénéficiaire TPT"]}, contact
    )

    assert attributes == {
        "PRENOM": "Jade",
        "TYPES_DE_CONTACT": ["Partenaire TpT", "Bénéficiaire TPT"],
    }
