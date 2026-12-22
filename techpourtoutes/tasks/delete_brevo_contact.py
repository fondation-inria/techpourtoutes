from celery import shared_task

from techpourtoutes.models import User
from techpourtoutes.services.brevo_api.delete_contact import DeleteBrevoContact
from techpourtoutes.services.brevo_api.mappings import brevo_list_ids_for

from ._retry import RETRY_KWARGS, raise_failure


@shared_task(bind=True, **RETRY_KWARGS)
def delete_brevo_contact_task(self, ext_id: str, list_ids: list[int]):
    if _is_back_on_a_list(ext_id):
        return
    result = DeleteBrevoContact(ext_id=ext_id, list_ids=list_ids)
    if result.failure:
        raise_failure(result)


# A retry may run after a later save put her back on a list: that save's upsert holds her now.
def _is_back_on_a_list(ext_id):
    user = User.all_objects.filter(pk=ext_id, brevo_sync_enabled=True).first()
    return bool(user and brevo_list_ids_for(user))
