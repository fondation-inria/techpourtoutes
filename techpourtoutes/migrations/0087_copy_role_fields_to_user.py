from django.db import migrations

# On its own, apart from the schema changes around it: Postgres refuses to alter a table while
# the deferred constraint checks of rows updated in the same transaction are pending.
# The copy changes no account: each keeps its `updated_at`, which the trigger would have moved,
# but leaves alone when the update writes it.
COPY_ROLE_FIELDS = """
CREATE TEMPORARY TABLE update_dates ON COMMIT DROP AS
SELECT id, updated_at FROM techpourtoutes_user;

UPDATE techpourtoutes_user AS account
SET is_pro = TRUE,
    structure_type = pro.legacy_structure_type,
    structure_name = pro.legacy_structure_name,
    structure_school_id = pro.legacy_structure_school_id,
    job_title = pro.legacy_job_title,
    engagements = pro.legacy_engagements
FROM techpourtoutes_pro AS pro
WHERE pro.user_ptr_id = account.id;

UPDATE techpourtoutes_user AS account
SET is_beneficiary = TRUE,
    birth_date = beneficiary.legacy_birth_date,
    has_requested_training_ambassador = beneficiary.legacy_has_requested_training_ambassador,
    skip_saved_job_posting_removal_modal =
        beneficiary.legacy_skip_saved_job_posting_removal_modal,
    skip_clicked_job_posting_removal_modal =
        beneficiary.legacy_skip_clicked_job_posting_removal_modal
FROM techpourtoutes_beneficiary AS beneficiary
WHERE beneficiary.user_ptr_id = account.id;

UPDATE techpourtoutes_user AS account
SET updated_at = kept.updated_at
FROM update_dates AS kept
WHERE kept.id = account.id AND kept.updated_at IS DISTINCT FROM account.updated_at;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0086_user_role_fields"),
    ]

    # Going back, the pro and beneficiary tables still hold their rows: 0089 filled them again.
    operations = [migrations.RunSQL(COPY_ROLE_FIELDS, reverse_sql=migrations.RunSQL.noop)]
