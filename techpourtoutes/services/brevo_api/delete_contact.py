from .base_service import BrevoApiBaseService


class DeleteBrevoContact(BrevoApiBaseService):
    """Forgets the account in Brevo: the contact goes, unless it is also in a list of no role of
    hers (a newsletter, say), which keeps it out of the lists of her roles only."""

    def perform(self, *, ext_id: str, list_ids: list[int]) -> None:
        self.request(method="get_contact", identifier=ext_id)
        contact_list_ids = set(self.brevo_response_body.list_ids)
        if not contact_list_ids - set(list_ids):
            self.request(method="delete_contact", ext_id=ext_id)
            return
        for list_id in contact_list_ids & set(list_ids):
            self.request(method="remove_contact_from_list", ext_id=ext_id, list_id=list_id)
