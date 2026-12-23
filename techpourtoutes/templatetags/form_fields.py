from django import template
from django.utils.html import format_html_join

register = template.Library()


@register.simple_tag
def field_aria(
    field="",
    *,
    id="",
    description="",
    errors=(),
    message="",
    variant="",
    required=None,
    invalid=None,
):
    """The ARIA state of a control, whose `aria-describedby` points at the ids
    `form_fields/base.html` and `form_fields/checkbox.html` write around it. `required` and
    `invalid` follow the field unless given: False leaves them out of a role that has none."""
    control_id = id or getattr(field, "auto_id", "")
    has_errors = bool(getattr(field, "errors", None) or errors)
    attributes = []
    if invalid is not False and (has_errors or variant == "error"):
        attributes.append(("aria-invalid", "true"))
    if required is None:
        required = getattr(getattr(field, "field", None), "required", False)
    if required:
        attributes.append(("aria-required", "true"))
    described_by = [
        f"{control_id}_{part}"
        for part, present in (("description", description), ("message", has_errors or message))
        if present
    ]
    if described_by:
        attributes.append(("aria-describedby", " ".join(described_by)))
    return format_html_join(" ", '{}="{}"', attributes)
