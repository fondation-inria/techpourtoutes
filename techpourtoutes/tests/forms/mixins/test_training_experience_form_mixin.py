import uuid

import pytest
from django import forms

from techpourtoutes.forms.mixins import TrainingExperienceFormMixin

pytestmark = pytest.mark.django_db


class _TrainingForm(TrainingExperienceFormMixin, forms.Form):
    school_id = forms.CharField(required=False)
    school_not_found = forms.BooleanField(required=False)
    formation_id = forms.CharField(required=False)
    formation_not_found = forms.BooleanField(required=False)


def test_school_scopes_are_those_of_the_school_it_holds(school):
    form = _TrainingForm(initial={"school_id": str(school.pk)})

    assert form.school_scopes == ["secondary"]


def test_school_scopes_follow_the_posted_school(school, higher_ed_school):
    higher_ed_school.secondary = True
    higher_ed_school.save()

    form = _TrainingForm(data={"school_id": str(higher_ed_school.pk)})

    assert form.school_scopes == ["secondary", "higher_ed"]


def test_a_school_typed_by_hand_fits_every_scope():
    form = _TrainingForm(initial={"school_id": "", "school_not_found": True})

    assert form.school_scopes == ["secondary", "higher_ed"]


def test_an_unknown_school_fits_no_scope():
    form = _TrainingForm(initial={"school_id": str(uuid.uuid4())})

    assert form.school_scopes == []


def test_formation_scopes_are_those_of_the_formation_it_holds(higher_ed_formation):
    form = _TrainingForm(initial={"formation_id": str(higher_ed_formation.pk)})

    assert form.formation_scopes == ["higher_ed"]
