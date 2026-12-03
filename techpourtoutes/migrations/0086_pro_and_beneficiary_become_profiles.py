"""`Pro` and `Beneficiary` stop inheriting from `User` and become profiles pointing at it.

The tables already hold one row per account, keyed by the account's id: the link column is only
renamed, so every row — and every foreign key pointing at one — is kept as it is."""

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
from django.db.models import OuterRef, Subquery
from django.db.migrations.operations.base import Operation

PROFILES = ("pro", "beneficiary")


class AlterModelBases(Operation):
    """Changes what a model inherits from, in the migration state only: the autodetector neither
    notices nor writes such a change."""

    reversible = True

    def __init__(self, name, bases):
        self.name = name
        self.bases = bases

    def state_forwards(self, app_label, state):
        state.models[app_label, self.name].bases = self.bases
        state.reload_model(app_label, self.name, delay=True)

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        pass

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        pass

    def describe(self):
        return f"Change the bases of {self.name}"


def copy_account_dates(apps, schema_editor):
    accounts = apps.get_model("techpourtoutes", "User")._base_manager.filter(pk=OuterRef("pk"))
    for name in PROFILES:
        apps.get_model("techpourtoutes", name)._base_manager.update(
            created_at=Subquery(accounts.values("created_at")),
            updated_at=Subquery(accounts.values("updated_at")),
        )


def _become_profile(name):
    return [
        AlterModelBases(name, bases=(models.Model,)),
        migrations.AlterModelManagers(name=name, managers=[]),
        migrations.RenameField(model_name=name, old_name="user_ptr", new_name="user"),
        migrations.AlterField(
            model_name=name,
            name="user",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                primary_key=True,
                related_name="%(class)s",
                serialize=False,
                to=settings.AUTH_USER_MODEL,
                verbose_name="compte",
            ),
        ),
        migrations.AddField(
            model_name=name,
            name="created_at",
            field=models.DateTimeField(
                auto_now_add=True,
                default=django.utils.timezone.now,
                help_text="date and time at which a record was created",
                verbose_name="créé le",
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name=name,
            name="updated_at",
            field=models.DateTimeField(
                auto_now=True,
                help_text="date and time at which a record was last updated",
                verbose_name="mis à jour le",
            ),
        ),
    ]


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0085_url_fields_max_length"),
    ]

    operations = [
        *_become_profile("pro"),
        *_become_profile("beneficiary"),
        migrations.RunPython(copy_account_dates, migrations.RunPython.noop),
    ]
