from types import SimpleNamespace

import pytest
from django.template import Context
from django.urls import resolve, reverse

from techpourtoutes.templatetags.coalition_page import is_coalition_page


def _on(url, **context):
    return Context({"request": SimpleNamespace(resolver_match=resolve(url)), **context})


@pytest.mark.parametrize("url_name, expected", [("coalition_home", True), ("program_home", False)])
def test_is_coalition_page_reads_the_page_shown(url_name, expected):
    assert is_coalition_page(_on(reverse(url_name))) is expected


@pytest.mark.parametrize(
    "path, expected",
    [("coalition_home", True), ("program_home", False), (None, False)],
)
def test_is_coalition_page_reads_the_path_it_is_given(path, expected):
    path = reverse(path) if path else "/nulle-part/"

    assert is_coalition_page(_on(reverse("program_home")), path) is expected


@pytest.mark.parametrize("is_beneficiary, expected", [(True, False), (False, True)])
def test_a_page_told_whom_it_speaks_to_is_the_coalitions_unless_to_a_beneficiary(
    is_beneficiary, expected
):
    context = _on(reverse("program_home"), is_beneficiary=is_beneficiary)

    assert is_coalition_page(context) is expected
