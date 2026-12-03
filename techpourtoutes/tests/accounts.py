"""Builds an unsaved profile from the fields of her account and of the role alike, each landing
where it belongs — as `Pro(...)` and `Beneficiary(...)` did when they were `User`s."""

from techpourtoutes.models import Beneficiary, Pro, User

_ACCOUNT_FIELDS = {field.name for field in User._meta.get_fields()}


def build_pro(**fields):
    return _build(Pro, fields)


def build_beneficiary(**fields):
    return _build(Beneficiary, fields)


def _build(profile_class, fields):
    account = {name: value for name, value in fields.items() if name in _ACCOUNT_FIELDS}
    role = {name: value for name, value in fields.items() if name not in _ACCOUNT_FIELDS}
    return profile_class(user=User(**account), **role)


def create_pro(**fields):
    return _saved(build_pro(**fields))


def create_beneficiary(**fields):
    return _saved(build_beneficiary(**fields))


def _saved(profile):
    profile.save()
    return profile
