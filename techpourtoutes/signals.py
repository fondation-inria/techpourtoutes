import sentry_sdk
from billiard.exceptions import WorkerLostError
from celery.signals import task_failure
from django.conf import settings
from django.db import connections, transaction
from django.db.models.signals import m2m_changed, post_migrate, post_save, pre_delete, pre_save
from django.dispatch import Signal

from techpourtoutes.services.brevo_api.mappings import brevo_list_ids_for, brevo_role_list_ids
from techpourtoutes.tasks.create_mentoree import create_mentoree_task
from techpourtoutes.tasks.delete_brevo_contact import delete_brevo_contact_task
from techpourtoutes.tasks.upsert_brevo_contact import upsert_brevo_contact_task
from techpourtoutes.utils.updated_at_triggers import install_updated_at_triggers

# Sent once a legal representative's signature is committed, with the `authorization`: what it
# unlocks follows from here, without the authorization knowing about it.
legal_representative_authorization_signed = Signal()


def _before_user_saved(sender, instance, update_fields=None, **kwargs):
    # Once saved, an account that left the last list of her roles holds none, like one that
    # never had any: what is on file tells them apart, read only when she holds none any more.
    instance._leaves_her_last_brevo_list = (
        settings.BREVO_SYNC_ENABLED
        and not update_fields
        and not instance._state.adding
        and not brevo_list_ids_for(instance)
        and _contact_was_previously_synced(instance)
        and bool(_brevo_list_ids_on_file(instance))
    )


def _brevo_list_ids_on_file(instance):
    on_file = type(instance)._base_manager.filter(pk=instance.pk).first()
    return brevo_list_ids_for(on_file) if on_file else set()


def _on_user_saved(sender, instance, update_fields=None, **kwargs):
    # Saving a few chosen fields is bookkeeping (a login code, a login date) that Brevo does not
    # hold; and only an account with a role has a contact there: losing the last one forgets it.
    if not settings.BREVO_SYNC_ENABLED or update_fields:
        return
    if not brevo_list_ids_for(instance):
        if instance._leaves_her_last_brevo_list:
            _schedule_contact_deletion(instance)
        return
    if instance.brevo_sync_enabled:
        _schedule_contact_upsert(instance, sender)
    elif _contact_was_previously_synced(instance):
        _schedule_contact_deletion(instance)
    _remember_sync_state(instance)


def _contact_was_previously_synced(instance):
    # True only when this row was loaded from the DB already opted in (set by User.from_db),
    # i.e. this save is a genuine opt-out rather than a never-synced contact.
    return getattr(instance, "_loaded_brevo_sync_enabled", False)


def _schedule_contact_upsert(instance, sender):
    pk, model_label = str(instance.pk), sender._meta.label
    transaction.on_commit(
        lambda: upsert_brevo_contact_task.delay(instance_pk=pk, model_label=model_label)
    )


# Every role's list, not only those she holds: her contact may still be in the list of a role she
# left without Brevo being told, as the pros migration 0091 made training ambassadors.
def _schedule_contact_deletion(instance):
    list_ids = sorted(brevo_role_list_ids())
    if not list_ids:
        return
    pk = str(instance.pk)
    transaction.on_commit(lambda: delete_brevo_contact_task.delay(ext_id=pk, list_ids=list_ids))


def _remember_sync_state(instance):
    # Keep the in-memory "previous" value in sync so a second save in the same request
    # is not treated as another opt-out (avoids a duplicate delete).
    instance._loaded_brevo_sync_enabled = instance.brevo_sync_enabled


def _on_user_deleted(sender, instance, **kwargs):
    if not settings.BREVO_SYNC_ENABLED or not instance.brevo_sync_enabled:
        return
    _schedule_contact_deletion(instance)


def _on_user_groups_changed(instance, action, reverse, **kwargs):
    """a user is `is_staff` only if he belongs to one or several groups."""
    if reverse or action not in {"post_add", "post_remove", "post_clear"}:
        return
    instance.is_staff = instance.is_superuser or instance.groups.exists()
    type(instance).all_objects.filter(pk=instance.pk).update(is_staff=instance.is_staff)


def _register_mentoree(sender, authorization, **kwargs):
    """A minor's mentoring was only waiting for her legal representative's signature."""
    create_mentoree_task.delay(beneficiary_pk=str(authorization.beneficiary.pk))


def _report_lost_task(sender, exception, **kwargs):
    """A worker process killed mid-task, out of memory say, cannot report anything itself: the
    worker's main process does, naming the task. A task that raised is the Celery integration's."""
    if not isinstance(exception, WorkerLostError):
        return
    sentry_sdk.capture_message(
        f"{sender.name} did not complete: {exception}",
        level="error",
        fingerprint=["celery-worker-lost", sender.name],
        tags={"celery_task": sender.name},
    )


def connect_lost_task_reporting():
    task_failure.connect(_report_lost_task, weak=False)


def connect_staff_flag_sync(model_cls):
    """Connect the m2m_changed handler keeping `is_staff` in step with the user's groups."""
    m2m_changed.connect(_on_user_groups_changed, sender=model_cls.groups.through, weak=False)


def connect_brevo_sync(model_cls):
    """Connect post_save (upsert) and pre_delete (delete) Brevo sync handlers for the given model.

    A save or a delete is signalled under the class the instance was loaded as: call this for
    `User` and for each of its proxies.
    """
    pre_save.connect(_before_user_saved, sender=model_cls, weak=False)
    post_save.connect(_on_user_saved, sender=model_cls, weak=False)
    pre_delete.connect(_on_user_deleted, sender=model_cls, weak=False)


def connect_mentoring_to_legal_representative_authorization():
    """Register the mentoree on Jobirl once her legal representative signs."""
    legal_representative_authorization_signed.connect(_register_mentoree, weak=False)


def connect_updated_at_triggers(app_config):
    post_migrate.connect(_on_migrated, sender=app_config)


def _on_migrated(sender, using, **kwargs):
    install_updated_at_triggers(connections[using])
