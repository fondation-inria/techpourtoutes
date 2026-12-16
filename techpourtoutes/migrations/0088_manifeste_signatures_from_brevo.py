from datetime import UTC, datetime

from django.db import migrations

BREVO_SIGNATORIES_WHO_ARE_NOT_PROS = 56
FIRST_BREVO_SIGNATURE = datetime(2026, 9, 29, tzinfo=UTC)


def create_brevo_signatures(apps, schema_editor):
    ManifesteSignature = apps.get_model("techpourtoutes", "ManifesteSignature")
    signatures = ManifesteSignature.objects.bulk_create(
        ManifesteSignature() for _ in range(BREVO_SIGNATORIES_WHO_ARE_NOT_PROS)
    )
    ManifesteSignature.objects.filter(pk__in=[signature.pk for signature in signatures]).update(
        created_at=FIRST_BREVO_SIGNATURE
    )


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0087_manifeste_signature"),
    ]

    operations = [
        migrations.RunPython(create_brevo_signatures, migrations.RunPython.noop),
    ]
