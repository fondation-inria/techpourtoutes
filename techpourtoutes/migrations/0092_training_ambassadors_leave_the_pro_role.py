from django.db import migrations

# Apart from 0090: Postgres refuses to alter a table while the deferred constraint checks of rows
# updated in the same transaction are pending. No account is edited by hand here: each keeps its
# `updated_at`, which the trigger would have moved, but leaves alone when the update writes it.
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

# Her structure was her school, which her parcours already names. The manifesto was a box every
# pro had to tick to sign up.
LEAVE_THE_PRO_ROLE = """
UPDATE techpourtoutes_user
SET is_pro = FALSE,
    is_training_ambassador = TRUE,
    engagements = array_remove(engagements, 'training_ambassador'),
    structure_type = '',
    structure_name = '',
    structure_school_id = NULL
WHERE 'training_ambassador' = ANY(engagements);

UPDATE techpourtoutes_user
SET manifesto_signed_at = created_at
WHERE is_pro OR is_training_ambassador;
"""

COME_BACK_TO_THE_PRO_ROLE = """
UPDATE techpourtoutes_user
SET is_pro = TRUE,
    is_training_ambassador = FALSE,
    engagements = array_append(engagements, 'training_ambassador')
WHERE is_training_ambassador;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("techpourtoutes", "0091_training_ambassador_role"),
    ]

    operations = [
        migrations.RunSQL(
            KEEP_UPDATE_DATES + LEAVE_THE_PRO_ROLE + RESTORE_UPDATE_DATES,
            reverse_sql=KEEP_UPDATE_DATES + COME_BACK_TO_THE_PRO_ROLE + RESTORE_UPDATE_DATES,
        ),
    ]
