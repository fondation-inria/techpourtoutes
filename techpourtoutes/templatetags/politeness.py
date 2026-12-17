from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def politeness(context, vous_form, tu_form):
    return tu_form if _speaks_to_a_beneficiary(context) else vous_form


# Only a beneficiary is said « tu ». A mail is told whom it speaks to; a page that is not, reads
# it on the visitor.
def _speaks_to_a_beneficiary(context):
    if context.get("is_coalition_page"):
        return False
    if "is_beneficiary" in context:
        return context["is_beneficiary"]
    return getattr(getattr(context.get("request"), "user", None), "is_beneficiary", False)
