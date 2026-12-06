from .base_service import BrevoApiBaseService


class RemoveBrevoContactFromLists(BrevoApiBaseService):
    """Takes the contact out of those of `list_ids` she is in, read from Brevo first."""

    def perform(self, *, ext_id: str, list_ids: set[int]) -> None:
        self.request(method="get_contact", identifier=ext_id)
        for list_id in list_ids & set(self.brevo_response_body.list_ids):
            self.request(method="remove_contact_from_list", ext_id=ext_id, list_id=list_id)
