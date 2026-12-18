import pytest
from django.core.exceptions import ValidationError

from techpourtoutes.models import EventRegistration


@pytest.mark.django_db
def test_a_user_registers_for_an_event_only_once(event, beneficiary):
    EventRegistration(event=event, user=beneficiary).save()

    with pytest.raises(ValidationError):
        EventRegistration(event=event, user=beneficiary).save()


@pytest.mark.django_db
def test_a_registration_names_who_registered_for_what(event, beneficiary):
    registration = EventRegistration(event=event, user=beneficiary)

    assert str(registration) == "Jade PETIT – Salon des métiers du numérique"
