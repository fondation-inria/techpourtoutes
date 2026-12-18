from django import template
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def described_by(field="", *, id="", description="", errors=(), message=""):
    """Points at the ids written by `form_fields/base.html` and `form_fields/checkbox.html`."""
    control_id = id or getattr(field, "auto_id", "")
    ids = []
    if description:
        ids.append(f"{control_id}_description")
    if getattr(field, "errors", None) or errors or message:
        ids.append(f"{control_id}_message")
    return format_html('aria-describedby="{}"', " ".join(ids)) if ids else ""
