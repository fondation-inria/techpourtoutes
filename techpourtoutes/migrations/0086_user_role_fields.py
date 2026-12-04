import django.contrib.postgres.fields
import django.db.models.deletion
from django.db import migrations, models

# A child model may not hold a field named like one of its parent's: the pro and beneficiary
# columns step aside as `legacy_*` until 0087 copied them onto the user, and 0089 drops them.
PRO_FIELDS = ("structure_type", "structure_name", "structure_school", "job_title", "engagements")
BENEFICIARY_FIELDS = (
    "birth_date",
    "has_requested_training_ambassador",
    "skip_saved_job_posting_removal_modal",
    "skip_clicked_job_posting_removal_modal",
)
ENGAGEMENTS = [
    ("mentor", "mentorer"),
    ("internships", "accueillir une stagiaire"),
    ("work_ambassador", "pitcher son métier"),
    ("training_ambassador", "devenir ambassadrice étudiante"),
    ("sponsor", "devenir mécène"),
    ("workshops", "organiser un atelier"),
    ("mobilize_structure", "engager sa structure"),
]
STRUCTURE_TYPES = [
    ("association", "Association"),
    ("higher_ed", "Établissement du supérieur"),
    ("school", "Collège ou lycée"),
    ("company", "Entreprise"),
    ("public_institution", "Institution publique"),
    ("retired", "Je suis à la retraite"),
    ("jobless", "Je suis sans emploi"),
]


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0085_url_fields_max_length"),
    ]

    operations = [
        migrations.AlterField(
            model_name="pro",
            name="structure_school",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to="techpourtoutes.school",
                verbose_name="établissement lié",
            ),
        ),
        *(
            migrations.RenameField(model_name="pro", old_name=name, new_name=f"legacy_{name}")
            for name in PRO_FIELDS
        ),
        *(
            migrations.RenameField(
                model_name="beneficiary", old_name=name, new_name=f"legacy_{name}"
            )
            for name in BENEFICIARY_FIELDS
        ),
        migrations.AddField(
            model_name="user",
            name="birth_date",
            field=models.DateField(blank=True, null=True, verbose_name="date de naissance"),
        ),
        migrations.AddField(
            model_name="user",
            name="is_pro",
            field=models.BooleanField(default=False, verbose_name="est une pro"),
        ),
        migrations.AddField(
            model_name="user",
            name="structure_type",
            field=models.CharField(
                blank=True,
                choices=STRUCTURE_TYPES,
                max_length=30,
                verbose_name="type de structure",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="structure_name",
            field=models.CharField(blank=True, max_length=255, verbose_name="nom de la structure"),
        ),
        migrations.AddField(
            model_name="user",
            name="structure_school",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="pros",
                to="techpourtoutes.school",
                verbose_name="établissement lié",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="job_title",
            field=models.CharField(blank=True, max_length=255, verbose_name="métier"),
        ),
        migrations.AddField(
            model_name="user",
            name="engagements",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(choices=ENGAGEMENTS, max_length=30),
                blank=True,
                default=list,
                verbose_name="engagements",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="is_beneficiary",
            field=models.BooleanField(default=False, verbose_name="est une bénéficiaire"),
        ),
        migrations.AddField(
            model_name="user",
            name="has_requested_training_ambassador",
            field=models.BooleanField(
                default=False,
                verbose_name="a demandé à être mise en contact avec une ambassadrice",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="skip_saved_job_posting_removal_modal",
            field=models.BooleanField(
                default=False,
                verbose_name="ne veut plus confirmer le retrait d’une offre de ses favoris",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="skip_clicked_job_posting_removal_modal",
            field=models.BooleanField(
                default=False,
                verbose_name="ne veut plus confirmer le retrait d’une candidature de son suivi",
            ),
        ),
    ]
