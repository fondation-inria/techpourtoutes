from django.db import migrations

import techpourtoutes.models.user

# Going back recreates both tables empty, before 0088 points the keys at them again.
REFILL_ROLE_TABLES = """
INSERT INTO techpourtoutes_pro (
    user_ptr_id,
    legacy_structure_type,
    legacy_structure_name,
    legacy_structure_school_id,
    legacy_job_title,
    legacy_engagements
)
SELECT id, structure_type, structure_name, structure_school_id, job_title, engagements
FROM techpourtoutes_user
WHERE is_pro;

INSERT INTO techpourtoutes_beneficiary (
    user_ptr_id,
    legacy_birth_date,
    legacy_has_requested_training_ambassador,
    legacy_skip_saved_job_posting_removal_modal,
    legacy_skip_clicked_job_posting_removal_modal
)
SELECT
    id,
    birth_date,
    has_requested_training_ambassador,
    skip_saved_job_posting_removal_modal,
    skip_clicked_job_posting_removal_modal
FROM techpourtoutes_user
WHERE is_beneficiary;
"""


class Migration(migrations.Migration):
    """Same names as the models they replace: content types, permissions and the admin's log
    stay as they were."""

    dependencies = [
        ("techpourtoutes", "0089_role_foreign_keys_to_user"),
    ]

    operations = [
        migrations.RunSQL(migrations.RunSQL.noop, reverse_sql=REFILL_ROLE_TABLES),
        migrations.DeleteModel(name="Beneficiary"),
        migrations.DeleteModel(name="Pro"),
        migrations.CreateModel(
            name="Beneficiary",
            fields=[],
            options={
                "verbose_name": "bénéficiaire",
                "verbose_name_plural": "bénéficiaires",
                "proxy": True,
                "indexes": [],
                "constraints": [],
            },
            bases=("techpourtoutes.user",),
            managers=[
                ("objects", techpourtoutes.models.user.RoleManager("is_beneficiary")),
                (
                    "all_objects",
                    techpourtoutes.models.user.RoleManager("is_beneficiary", active_only=False),
                ),
            ],
        ),
        migrations.CreateModel(
            name="Pro",
            fields=[],
            options={
                "verbose_name": "pro",
                "verbose_name_plural": "pros",
                "proxy": True,
                "indexes": [],
                "constraints": [],
            },
            bases=("techpourtoutes.user",),
            managers=[
                ("objects", techpourtoutes.models.user.RoleManager("is_pro")),
                (
                    "all_objects",
                    techpourtoutes.models.user.RoleManager("is_pro", active_only=False),
                ),
            ],
        ),
    ]
