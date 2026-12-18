from datetime import date

from django.db import migrations
from django.utils import timezone

# Kept as a literal, not imported from the app: a migration must stay runnable from an empty
# database whatever the code becomes later.
SCHOOL_YEAR_ROLLOVER_MONTH = 8


def date_undated_training_experiences(apps, schema_editor):
    """The experiences pros gave before 0026 have no dates: each was her training of the school
    year she gave it in, and a pro had only one, so no two of hers can fall on the same year."""
    TrainingExperience = apps.get_model("techpourtoutes", "TrainingExperience")
    for experience in TrainingExperience.objects.filter(start_date__isnull=True):
        start_year = _school_year_start(timezone.localdate(experience.created_at))
        experience.start_date = date(start_year, 9, 1)
        experience.end_date = date(start_year + 1, 8, 31)
        experience.save(update_fields=["start_date", "end_date"])


def _school_year_start(day):
    return day.year if day.month > SCHOOL_YEAR_ROLLOVER_MONTH else day.year - 1


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0097_user_discord_terms_accepted_at"),
    ]

    operations = [
        migrations.RunPython(date_undated_training_experiences, migrations.RunPython.noop),
    ]
