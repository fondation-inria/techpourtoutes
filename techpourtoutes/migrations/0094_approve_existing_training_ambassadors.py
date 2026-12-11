from django.apps import apps as global_apps
from django.db import migrations

# Kept as a literal, not imported from the app: a migration must stay runnable from an empty
# database whatever the code becomes later.
MODERATOR_GROUP_NAME = "Chargée de mission"
# She decides on a request, seeing the training it is made from, and edits nothing else.
DECISION_PERMISSIONS = [
    ("trainingambassador", "view_trainingambassador"),
    ("trainingambassador", "change_trainingambassador"),
    ("trainingexperience", "view_trainingexperience"),
]

# Apart from 0093, like 0092 from 0091: Postgres refuses to alter a table while the deferred
# constraint checks of rows updated in the same transaction are pending. No account is edited by
# hand here: each keeps its `updated_at`, which the trigger would have moved.
KEEP_UPDATE_DATES = """
CREATE TEMPORARY TABLE update_dates ON COMMIT DROP AS
SELECT id, updated_at FROM techpourtoutes_user;
"""
RESTORE_UPDATE_DATES = """
UPDATE techpourtoutes_user AS account
SET updated_at = kept.updated_at
FROM update_dates AS kept
WHERE kept.id = account.id AND kept.updated_at IS DISTINCT FROM account.updated_at;
"""

# Nobody decided on them: they became ambassadors before the team had to.
APPROVE = """
UPDATE techpourtoutes_user
SET training_ambassador_status = 'approved'
WHERE is_training_ambassador;
"""


def _decision_permissions(apps):
    # Permissions are normally created by the `post_migrate` signal, too late to hand them to a
    # group here: see 0056.
    from django.contrib.auth.management import create_permissions

    create_permissions(global_apps.get_app_config("techpourtoutes"), apps=apps, verbosity=0)
    Permission = apps.get_model("auth", "Permission")
    return [
        Permission.objects.get(
            content_type__app_label="techpourtoutes",
            content_type__model=model,
            codename=codename,
        )
        for model, codename in DECISION_PERMISSIONS
    ]


def grant_decision_permissions(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    group, _ = Group.objects.get_or_create(name=MODERATOR_GROUP_NAME)
    group.permissions.add(*_decision_permissions(apps))


def revoke_decision_permissions(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for group in Group.objects.filter(name=MODERATOR_GROUP_NAME):
        group.permissions.remove(*_decision_permissions(apps))


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0093_user_training_ambassador_status"),
        ("auth", "0001_initial"),
        ("contenttypes", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            KEEP_UPDATE_DATES + APPROVE + RESTORE_UPDATE_DATES,
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.RunPython(grant_decision_permissions, revoke_decision_permissions),
    ]
