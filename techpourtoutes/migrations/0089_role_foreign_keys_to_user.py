import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

PRO_ONLY = {"is_pro": True}
BENEFICIARY_ONLY = {"is_beneficiary": True}


class Migration(migrations.Migration):
    """Every key already held the account's id: only the constraint moves to the user table."""

    dependencies = [
        ("techpourtoutes", "0088_copy_role_fields_to_user"),
    ]

    operations = [
        migrations.AlterField(
            model_name="event",
            name="created_by",
            field=models.ForeignKey(
                blank=True,
                limit_choices_to=PRO_ONLY,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="events",
                to=settings.AUTH_USER_MODEL,
                verbose_name="pro",
            ),
        ),
        migrations.AlterField(
            model_name="historicalevent",
            name="created_by",
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                limit_choices_to=PRO_ONLY,
                null=True,
                on_delete=django.db.models.deletion.DO_NOTHING,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
                verbose_name="pro",
            ),
        ),
        migrations.AlterField(
            model_name="workshoprequest",
            name="pro",
            field=models.ForeignKey(
                limit_choices_to=PRO_ONLY,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="workshop_requests",
                to=settings.AUTH_USER_MODEL,
                verbose_name="pro",
            ),
        ),
        migrations.AlterField(
            model_name="savedevent",
            name="beneficiary",
            field=models.ForeignKey(
                limit_choices_to=BENEFICIARY_ONLY,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="event_saves",
                to=settings.AUTH_USER_MODEL,
                verbose_name="bénéficiaire",
            ),
        ),
        migrations.AlterField(
            model_name="savedjobposting",
            name="beneficiary",
            field=models.ForeignKey(
                limit_choices_to=BENEFICIARY_ONLY,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="job_posting_saves",
                to=settings.AUTH_USER_MODEL,
                verbose_name="bénéficiaire",
            ),
        ),
        migrations.AlterField(
            model_name="clickedjobposting",
            name="beneficiary",
            field=models.ForeignKey(
                limit_choices_to=BENEFICIARY_ONLY,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="job_posting_clicks",
                to=settings.AUTH_USER_MODEL,
                verbose_name="bénéficiaire",
            ),
        ),
        migrations.AlterField(
            model_name="makeuseproject",
            name="beneficiary",
            field=models.ForeignKey(
                blank=True,
                limit_choices_to=BENEFICIARY_ONLY,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="makeuse_projects",
                to=settings.AUTH_USER_MODEL,
                verbose_name="bénéficiaire",
            ),
        ),
        migrations.AlterField(
            model_name="legalrepresentativeauthorization",
            name="beneficiary",
            field=models.OneToOneField(
                limit_choices_to=BENEFICIARY_ONLY,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="legal_representative_authorization",
                to=settings.AUTH_USER_MODEL,
                verbose_name="bénéficiaire",
            ),
        ),
        migrations.AlterField(
            model_name="event",
            name="saved_by",
            field=models.ManyToManyField(
                related_name="saved_events",
                through="techpourtoutes.SavedEvent",
                to=settings.AUTH_USER_MODEL,
                verbose_name="sauvegardé par",
            ),
        ),
        migrations.AlterField(
            model_name="jobposting",
            name="saved_by",
            field=models.ManyToManyField(
                related_name="saved_job_postings",
                through="techpourtoutes.SavedJobPosting",
                to=settings.AUTH_USER_MODEL,
                verbose_name="sauvegardée par",
            ),
        ),
        migrations.AlterField(
            model_name="jobposting",
            name="clicked_by",
            field=models.ManyToManyField(
                related_name="clicked_job_postings",
                through="techpourtoutes.ClickedJobPosting",
                to=settings.AUTH_USER_MODEL,
                verbose_name="cliquée par",
            ),
        ),
    ]
