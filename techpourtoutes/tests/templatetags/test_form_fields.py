from types import SimpleNamespace

import pytest

from techpourtoutes.templatetags.form_fields import field_aria


def _field(errors=(), required=False):
    return SimpleNamespace(
        auto_id="id_email", errors=list(errors), field=SimpleNamespace(required=required)
    )


@pytest.mark.parametrize(
    "field, context, attributes",
    [
        (_field(), {}, ""),
        (_field(), {"description": "Format attendu"}, 'aria-describedby="id_email_description"'),
        (
            _field(["Invalide"]),
            {},
            'aria-invalid="true" aria-describedby="id_email_message"',
        ),
        (_field(), {"message": "Champ figé"}, 'aria-describedby="id_email_message"'),
        (
            _field(),
            {"errors": ["Invalide"]},
            'aria-invalid="true" aria-describedby="id_email_message"',
        ),
        (_field(), {"variant": "error"}, 'aria-invalid="true"'),
        (
            _field(["Invalide"]),
            {"description": "Format attendu"},
            'aria-invalid="true" aria-describedby="id_email_description id_email_message"',
        ),
        (
            _field(["Invalide"]),
            {"id": "email"},
            'aria-invalid="true" aria-describedby="email_message"',
        ),
    ],
)
def test_field_aria_says_the_state_of_the_control_and_names_what_is_written_around_it(
    field, context, attributes
):
    assert field_aria(field, **context) == attributes


@pytest.mark.parametrize(
    "field, required, attributes",
    [
        (_field(required=True), None, 'aria-required="true"'),
        (_field(), True, 'aria-required="true"'),
        (_field(required=True), False, ""),
    ],
)
def test_field_aria_follows_the_field_unless_told_whether_it_is_required(
    field, required, attributes
):
    assert field_aria(field, required=required) == attributes


def test_field_aria_leaves_the_invalid_state_to_the_controls_of_a_group():
    assert field_aria(_field(["Invalide"]), invalid=False) == (
        'aria-describedby="id_email_message"'
    )


def test_field_aria_is_empty_for_a_control_without_a_field():
    assert field_aria("", id="event_free") == ""
