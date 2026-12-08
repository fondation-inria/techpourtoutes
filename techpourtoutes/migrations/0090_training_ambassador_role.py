import django.contrib.postgres.fields
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import techpourtoutes.models.user

class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0089_pro_and_beneficiary_proxies"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="is_training_ambassador",
            field=models.BooleanField(default=False, verbose_name="est une ambassadrice étudiante"),
        ),
        migrations.AddField(
            model_name="user",
            name="manifesto_signed_at",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="a adhéré au manifeste le"
            ),
        ),
        migrations.AlterField(
            model_name="user",
            name="engagements",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(
                    choices=[
                        ("mentor", "mentorer"),
                        ("internships", "accueillir une stagiaire"),
                        ("work_ambassador", "pitcher son métier"),
                        ("sponsor", "devenir mécène"),
                        ("workshops", "organiser un atelier"),
                        ("mobilize_structure", "engager sa structure"),
                    ],
                    max_length=30,
                ),
                blank=True,
                default=list,
                verbose_name="engagements",
            ),
        ),
        migrations.CreateModel(
            name="TrainingAmbassador",
            fields=[],
            options={
                "verbose_name": "ambassadrice étudiante",
                "verbose_name_plural": "ambassadrices étudiantes",
                "proxy": True,
                "indexes": [],
                "constraints": [],
            },
            bases=("techpourtoutes.user",),
            managers=[
                ("objects", techpourtoutes.models.user.RoleManager("is_training_ambassador")),
                (
                    "all_objects",
                    techpourtoutes.models.user.RoleManager(
                        "is_training_ambassador", active_only=False
                    ),
                ),
            ],
        ),
    ]
