from types import SimpleNamespace

import pytest

from techpourtoutes.templatetags.form_fields import described_by


def _field(errors=()):
    return SimpleNamespace(auto_id="id_email", errors=list(errors))


@pytest.mark.parametrize(
    "field, context, attribute",
    [
        (_field(), {}, ""),
        (_field(), {"description": "Format attendu"}, 'aria-describedby="id_email_description"'),
        (_field(["Invalide"]), {}, 'aria-describedby="id_email_message"'),
        (_field(), {"message": "Champ figé"}, 'aria-describedby="id_email_message"'),
        (_field(), {"errors": ["Invalide"]}, 'aria-describedby="id_email_message"'),
        (
            _field(["Invalide"]),
            {"description": "Format attendu"},
            'aria-describedby="id_email_description id_email_message"',
        ),
        (
            _field(["Invalide"]),
            {"id": "email"},
            'aria-describedby="email_message"',
        ),
    ],
)
def test_described_by_names_what_is_written_around_the_control(field, context, attribute):
    assert described_by(field, **context) == attribute


def test_described_by_is_empty_for_a_control_without_a_field():
    assert described_by("", id="event_free") == ""
