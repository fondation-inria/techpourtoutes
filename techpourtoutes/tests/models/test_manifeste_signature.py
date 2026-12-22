import pytest
from django.core.exceptions import ValidationError

from techpourtoutes.models import ManifesteSignature


def _signature(**overrides):
    return ManifesteSignature(
        **{
            "first_name": "Manon",
            "last_name": "Desbordes",
            "email": "manon@example.com",
            "structure_name": "Latitudes",
            **overrides,
        }
    )


@pytest.mark.django_db
def test_an_address_signs_the_manifeste_only_once():
    _signature().save()

    with pytest.raises(ValidationError):
        _signature(first_name="Zoé").save()


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["first_name", "last_name", "email", "structure_name"])
def test_a_signature_requires_every_field(field):
    with pytest.raises(ValidationError) as error:
        _signature(**{field: ""}).save()

    assert list(error.value.message_dict) == [field]
