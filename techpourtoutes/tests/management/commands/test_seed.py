from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from techpourtoutes.forms.fields import UploadedImageKeyField
from techpourtoutes.models import (
    Beneficiary,
    Event,
    JobPosting,
    MakeuseProject,
    Pro,
    TrainingExperience,
)
from techpourtoutes.models.makeuse_project import IMAGE_PREFIX
from techpourtoutes.utils.dates import compute_age

# The seed saves an image: keep it off the local media folder.
pytestmark = pytest.mark.usefixtures("s3_storages")


@pytest.mark.django_db
def test_seed_refuses_when_disabled():
    with override_settings(SEED_ENABLED=False):
        with pytest.raises(CommandError):
            call_command("seed")


@pytest.mark.django_db
def test_seed_creates_admin_pro_with_configured_credentials_without_printing_the_password():
    stdout = StringIO()
    with override_settings(
        SEED_ENABLED=True,
        SEED_ADMIN_EMAIL="reviewer@example.com",
        SEED_ADMIN_PASSWORD="s3cret-review-pass",
    ):
        call_command("seed", stdout=stdout)

    pro = Pro.objects.get(user__email="reviewer@example.com")
    assert pro.user.check_password("s3cret-review-pass")
    assert "s3cret-review-pass" not in stdout.getvalue()


@pytest.mark.django_db
def test_seed_is_idempotent():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")
        call_command("seed")

    assert Pro.objects.filter(user__email="admin@techpourtoutes.io").count() == 1


@pytest.mark.django_db
def test_seed_creates_beneficiary_with_configured_credentials():
    with override_settings(
        SEED_ENABLED=True,
        SEED_BENEFICIARY_EMAIL="reviewer-beneficiary@example.com",
    ):
        call_command("seed")

    beneficiary = Beneficiary.objects.get(user__email="reviewer-beneficiary@example.com")
    assert TrainingExperience.objects.filter(user=beneficiary.user).exists()


@pytest.mark.django_db
def test_seed_beneficiary_is_idempotent():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")
        call_command("seed")

    assert Beneficiary.objects.filter(user__email="beneficiary@techpourtoutes.io").count() == 1
    assert (
        TrainingExperience.objects.filter(user__email="beneficiary@techpourtoutes.io").count() == 1
    )


@pytest.mark.django_db
def test_seed_creates_an_adult_student_a_minor_pupil_and_an_admin_pro_per_team_email():
    with override_settings(
        SEED_ENABLED=True,
        SEED_ADMIN_PASSWORD="s3cret-review-pass",
        SEED_TEAM_EMAILS=["abc@example.com", "def@example.com"],
    ):
        call_command("seed")

    for name in ("abc", "def"):
        student = Beneficiary.objects.get(user__email=f"{name}+etudiante@example.com")
        assert compute_age(student.birth_date) >= 18
        assert student.user.training_experiences.get().formation.higher_ed

        pupil = Beneficiary.objects.get(user__email=f"{name}+lyceenne@example.com")
        assert compute_age(pupil.birth_date) < 18
        assert pupil.user.training_experiences.get().formation.secondary

        pro = Pro.objects.get(user__email=f"{name}+pro@example.com")
        assert pro.user.is_superuser
        assert pro.user.check_password("s3cret-review-pass")


@pytest.mark.django_db
def test_seed_team_accounts_are_idempotent():
    with override_settings(SEED_ENABLED=True, SEED_TEAM_EMAILS=["abc@example.com"]):
        call_command("seed")
        call_command("seed")

    assert Beneficiary.objects.filter(user__email__startswith="abc+").count() == 2
    assert Pro.objects.filter(user__email__startswith="abc+").count() == 1


@pytest.mark.django_db
def test_seed_team_accounts_replace_the_default_ones():
    from techpourtoutes.models import Event

    with override_settings(SEED_ENABLED=True, SEED_TEAM_EMAILS=["abc@example.com"]):
        call_command("seed")

    assert not Pro.objects.filter(user__email="admin@techpourtoutes.io").exists()
    assert not Beneficiary.objects.filter(user__email="beneficiary@techpourtoutes.io").exists()
    assert Event.objects.filter(created_by__user__email="abc+pro@example.com").exists()


@pytest.mark.django_db
def test_seed_creates_one_approved_upcoming_event_per_category():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")

    events = Event.objects.approved().upcoming()
    assert {event.category for event in events} == set(Event.Category)


@pytest.mark.django_db
def test_seed_events_have_multiline_descriptions():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")

    events = Event.objects.all()
    assert events.exists()
    for event in events:
        assert "\n\n" in event.description


@pytest.mark.django_db
def test_seed_includes_events_that_require_registration_or_candidacy():
    """A few seeded events carry a real registration link, so the participation CTA is testable."""

    with override_settings(SEED_ENABLED=True):
        call_command("seed")

    non_open = Event.objects.exclude(access_type=Event.AccessType.OPEN)
    assert non_open.exists()
    assert all(event.registration_url for event in non_open)


@pytest.mark.django_db
def test_seed_creates_makeuse_projects_with_an_image_and_a_demo():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")

    projects = MakeuseProject.objects.all()
    assert projects.count() == 8
    assert projects.filter(slug="laventure-tech").exists()
    for project in projects:
        assert project.image.read()
        assert UploadedImageKeyField(prefix=IMAGE_PREFIX).clean(project.image.name)
        assert project.demo_url


@pytest.mark.django_db
def test_seed_makeuse_projects_are_idempotent():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")
        call_command("seed")

    assert MakeuseProject.objects.count() == 8


@pytest.mark.django_db
def test_seed_creates_more_than_a_page_of_higher_ed_internships_and_a_few_of_three_other_kinds():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")

    assert (
        JobPosting.objects.filter(category=JobPosting.Category.HIGHER_ED_INTERNSHIP).count() > 20
    )
    assert JobPosting.objects.filter(category=JobPosting.Category.APPRENTICESHIP).exists()
    assert JobPosting.objects.filter(category=JobPosting.Category.FIRST_JOB).exists()
    assert JobPosting.objects.filter(category=JobPosting.Category.TROISIEME_INTERNSHIP).exists()
    assert not JobPosting.objects.filter(category=JobPosting.Category.SECONDE_INTERNSHIP).exists()
    assert not JobPosting.objects.filter(department_code="").exists()


@pytest.mark.django_db
def test_seed_job_postings_are_idempotent():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")
        count = JobPosting.objects.count()
        call_command("seed")

    assert JobPosting.objects.count() == count


@pytest.mark.django_db
def test_seed_job_postings_are_idempotent_once_unpublished():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")
        JobPosting.objects.update(hidden=True)
        count = JobPosting.all_objects.count()
        call_command("seed")

    assert JobPosting.all_objects.count() == count


@pytest.mark.django_db
def test_seed_events_are_idempotent():
    with override_settings(SEED_ENABLED=True):
        call_command("seed")
        count = Event.objects.count()
        call_command("seed")

    assert Event.objects.count() == count
