from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from django.db import migrations

BREVO_SIGNATURES_OF_NON_PROS_BY_DATE = {
    date(2026, 5, 15): 1,
    date(2026, 7, 2): 7,
    date(2026, 7, 10): 1,
    date(2026, 7, 21): 1,
    date(2026, 12, 1): 39,
    date(2026, 12, 7): 1,
    date(2026, 12, 9): 3,
    date(2026, 12, 11): 1,
    date(2026, 12, 13): 2,
}


def create_brevo_signatures(apps, schema_editor):
    ManifesteSignature = apps.get_model("techpourtoutes", "ManifesteSignature")
    for day, count in BREVO_SIGNATURES_OF_NON_PROS_BY_DATE.items():
        signatures = ManifesteSignature.objects.bulk_create(
            ManifesteSignature() for _ in range(count)
        )
        ManifesteSignature.objects.filter(pk__in=[signature.pk for signature in signatures]).update(
            created_at=datetime.combine(day, time(12), tzinfo=ZoneInfo("Europe/Paris"))
        )


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0087_manifeste_signature"),
    ]

    operations = [
        migrations.RunPython(create_brevo_signatures, migrations.RunPython.noop),
    ]
