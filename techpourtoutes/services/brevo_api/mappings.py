from datetime import date, datetime

from django.conf import settings
from phonenumber_field.phonenumber import PhoneNumber

from techpourtoutes.models import Beneficiary, Pro

BREVO_MULTIPLE_CHOICE_FIELDS = {"civility", "structure_type", "engagements"}

BREVO_PRO_CONSTANT_ATTRIBUTES = {
    "TYPES_DE_CONTACT": ["Coalition TPT"],
}

BREVO_BENEFICIARY_CONSTANT_ATTRIBUTES = {
    "TYPES_DE_CONTACT": ["Beneficiaire TPT"],
}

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

USER_FIELDS = ["email", "first_name", "last_name", "civility"]

PRO_USER_FIELDS = USER_FIELDS + ["postal_code"]
PRO_FIELDS = ["job_title", "structure_type", "structure_name", "engagements"]

BENEFICIARY_FIELDS = ["birth_date"]


def brevo_attributes_for(instance) -> dict | None:
    if _is_pro(instance):
        attrs = _attributes_from(instance.user, PRO_USER_FIELDS) | _attributes_from(
            instance, PRO_FIELDS
        )
        return {**attrs, **_phone_attributes(instance.user), **BREVO_PRO_CONSTANT_ATTRIBUTES}
    if _is_beneficiary(instance):
        attrs = _attributes_from(instance.user, USER_FIELDS) | _attributes_from(
            instance, BENEFICIARY_FIELDS
        )
        return {
            **attrs,
            **_phone_attributes(instance.user),
            **BREVO_BENEFICIARY_CONSTANT_ATTRIBUTES,
        }
    return None


def brevo_attributes_for_manifeste_signatory(
    *, first_name, last_name, email, structure_name
) -> dict:
    return {
        FIELD_TO_BREVO_ATTR["email"]: email,
        FIELD_TO_BREVO_ATTR["first_name"]: first_name,
        FIELD_TO_BREVO_ATTR["last_name"]: last_name,
        FIELD_TO_BREVO_ATTR["structure_name"]: structure_name,
        **BREVO_PRO_CONSTANT_ATTRIBUTES,
    }


def brevo_attributes_for_upcoming_feature_notification(*, email) -> dict:
    return {FIELD_TO_BREVO_ATTR["email"]: email}


def brevo_attributes_for_legal_representative(*, email) -> dict:
    return {FIELD_TO_BREVO_ATTR["email"]: email}


def brevo_list_id_for(instance) -> int | None:
    if _is_pro(instance):
        return settings.BREVO_PRO_LIST_ID
    if _is_beneficiary(instance):
        return settings.BREVO_BENEFICIARY_LIST_ID
    return None


# ------------------- private -------------------


def _is_pro(instance) -> bool:
    return isinstance(instance, Pro)


def _is_beneficiary(instance) -> bool:
    return isinstance(instance, Beneficiary)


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
