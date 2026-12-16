from datetime import date, datetime
from typing import NamedTuple

from django.conf import settings
from phonenumber_field.phonenumber import PhoneNumber

BREVO_MULTIPLE_CHOICE_FIELDS = {"civility", "structure_type", "engagements"}

FIELD_TO_BREVO_ATTR = {
    "email": "EMAIL",
    "first_name": "PRENOM",
    "last_name": "NOM",
    "phone": "SMS",
    "civility": "CIVILITE",
    "job_title": "JOB_TITLE",
    "structure_type": "STRUCTURE_TYPE",
    "structure_name": "NOM_DE_LA_STRUCTURE",
    "postal_code": "CODE_POSTAL",
    "engagements": "ENGAGEMENTS",
    "birth_date": "DATE_DE_NAISSANCE",
}

# Brevo holds one set of attributes per contact, whatever her lists: a field her roles leave
# empty is sent empty, so that what she erased is erased there too.
FIELDS = [
    "email",
    "first_name",
    "last_name",
    "civility",
    "job_title",
    "structure_type",
    "structure_name",
    "postal_code",
    "engagements",
    "birth_date",
]


class _Role(NamedTuple):
    list_setting: str
    contact_type: str


# Read on the account: a training ambassador only counts once the team approved her request.
_ROLES = {
    "is_pro": _Role("BREVO_PRO_LIST_ID", "Coalition TPT"),
    "is_approved_training_ambassador": _Role(
        "BREVO_TRAINING_AMBASSADOR_LIST_ID", "Ambassadrice TPT"
    ),
    "is_beneficiary": _Role("BREVO_BENEFICIARY_LIST_ID", "Beneficiaire TPT"),
}


def brevo_attributes_for(instance) -> dict | None:
    """One contact per account, typed by every role she holds."""
    roles = _held_roles(instance)
    if not roles:
        return None
    return {
        **_attributes_from(instance, FIELDS),
        **_phone_attributes(instance),
        "TYPES_DE_CONTACT": [role.contact_type for role in roles],
    }


def brevo_attributes_for_manifeste_signatory(
    *, first_name, last_name, email, structure_name
) -> dict:
    return {
        FIELD_TO_BREVO_ATTR["email"]: email,
        FIELD_TO_BREVO_ATTR["first_name"]: first_name,
        FIELD_TO_BREVO_ATTR["last_name"]: last_name,
        FIELD_TO_BREVO_ATTR["structure_name"]: structure_name,
        "TYPES_DE_CONTACT": [_ROLES["is_pro"].contact_type],
    }


def brevo_attributes_for_upcoming_feature_notification(*, email) -> dict:
    return {FIELD_TO_BREVO_ATTR["email"]: email}


def brevo_attributes_for_legal_representative(*, email) -> dict:
    return {FIELD_TO_BREVO_ATTR["email"]: email}


def brevo_list_ids_for(instance) -> set[int]:
    """The lists of the roles she holds."""
    return _list_ids(_held_roles(instance))


def brevo_list_ids_left_by(instance) -> set[int]:
    """The lists of the roles she does not hold, which her contact may still be in from a role
    she left."""
    return brevo_role_list_ids() - brevo_list_ids_for(instance)


def brevo_role_list_ids() -> set[int]:
    """The lists of every role, held or not."""
    return _list_ids(_ROLES.values())


# ------------------- private -------------------


def _held_roles(instance):
    return [role for flag, role in _ROLES.items() if getattr(instance, flag)]


def _list_ids(roles) -> set[int]:
    """A list left unset in the environment is 0, which Brevo knows nothing of."""
    return {getattr(settings, role.list_setting) for role in roles} - {0}


def _phone_attributes(instance) -> dict:
    if not instance.phone:
        return {}
    return {
        FIELD_TO_BREVO_ATTR["phone"]: instance.phone.as_e164,
        "TELEPHONE_RAW_NUMBER": instance.phone.as_e164.replace("+", "00"),
    }


def _attributes_from(instance, fields: list[str]) -> dict:
    result = {}
    for field in fields:
        value = _serialize(getattr(instance, field))
        if field in BREVO_MULTIPLE_CHOICE_FIELDS:
            field_meta = instance._meta.get_field(field)
            choices = dict(getattr(field_meta, "base_field", field_meta).choices)
            values = value if isinstance(value, list) else [value]
            value = [str(choices[v]) for v in values if v]
        attribute = FIELD_TO_BREVO_ATTR[field]
        if isinstance(attribute, list):
            for attr_name in attribute:
                result[attr_name] = value
        else:
            result[attribute] = value
    return result


def _serialize(value):
    if value is None:
        return None
    if isinstance(value, PhoneNumber):
        return value.as_e164
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value
