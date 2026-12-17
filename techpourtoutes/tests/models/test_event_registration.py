import pytest
from django.core.exceptions import ValidationError

from techpourtoutes.models import EventRegistration


@pytest.mark.django_db
def test_a_user_registers_for_an_event_only_once(event, beneficiary):
    EventRegistration(event=event, user=beneficiary).save()

    with pytest.raises(ValidationError):
        EventRegistration(event=event, user=beneficiary).save()


@pytest.mark.django_db
def test_a_registration_is_reachable_from_both_sides(event, beneficiary):
    registration = EventRegistration(event=event, user=beneficiary)
    registration.save()

    assert list(event.registrations.all()) == [registration]
    assert list(beneficiary.event_registrations.all()) == [registration]
    assert registration.created_at is not None
    assert str(registration) == "Jade PETIT – Salon des métiers du numérique"
