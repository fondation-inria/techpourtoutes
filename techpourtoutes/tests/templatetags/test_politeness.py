from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser
from django.template import Context

from techpourtoutes.templatetags.politeness import politeness


def _said(**context):
    return politeness(Context(context), "vous", "tu")


def _request_of(user):
    return SimpleNamespace(user=user)


@pytest.mark.parametrize("is_beneficiary, said", [(True, "tu"), (False, "vous")])
def test_politeness_follows_whom_the_context_says_it_speaks_to(is_beneficiary, said):
    beneficiary = SimpleNamespace(is_beneficiary=True)

    assert _said(is_beneficiary=is_beneficiary, request=_request_of(beneficiary)) == said


@pytest.mark.parametrize(
    "user, said",
    [
        (SimpleNamespace(is_beneficiary=True), "tu"),
        (SimpleNamespace(is_beneficiary=False), "vous"),
        (AnonymousUser(), "vous"),
    ],
)
def test_politeness_reads_the_visitor_when_the_context_says_nothing(user, said):
    assert _said(request=_request_of(user)) == said


def test_politeness_says_vous_without_a_request():
    assert _said() == "vous"


def test_politeness_says_vous_on_a_coalition_page_even_to_a_beneficiary():
    assert _said(is_coalition_page=True, is_beneficiary=True) == "vous"
