from techpourtoutes.services.base import BaseService
from techpourtoutes.services.brevo_api.mappings import (
    brevo_attributes_for,
    brevo_list_ids_for,
    brevo_list_ids_left_by,
)
from techpourtoutes.services.brevo_api.remove_contact_from_lists import (
    RemoveBrevoContactFromLists,
)
from techpourtoutes.services.brevo_api.upsert_contact import UpsertBrevoContact


class SyncBrevoContact(BaseService):
    def perform(self, *, instance) -> None:
        list_ids = sorted(brevo_list_ids_for(instance))
        attributes = brevo_attributes_for(instance)
        if not list_ids or attributes is None:
            return
        result = self._sync_contact(str(instance.pk), list_ids, attributes)
        if result.failure:
            self.fail_with_errors(result)
        result = RemoveBrevoContactFromLists(
            ext_id=str(instance.pk), list_ids=brevo_list_ids_left_by(instance)
        )
        if result.failure:
            self.fail_with_errors(result)

    def _sync_contact(self, ext_id, list_ids, attributes):
        result = UpsertBrevoContact(ext_id=ext_id, list_ids=list_ids, attributes=attributes)
        if self._is_sms_conflict(result):
            return UpsertBrevoContact(
                ext_id=ext_id,
                list_ids=list_ids,
                attributes={k: v for k, v in attributes.items() if k != "SMS"},
            )
        return result

    @staticmethod
    def _is_sms_conflict(result) -> bool:
        if not result.errors:
            return False
        return "SMS" in result.errors[0] and "already associated" in result.errors[0]
