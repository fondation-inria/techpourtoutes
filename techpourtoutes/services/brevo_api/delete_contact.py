from .base_service import BrevoApiBaseService


class DeleteBrevoContact(BrevoApiBaseService):
    """Forgets the account in Brevo: the contact goes, unless it is also in a list of no role of
    hers (a newsletter, say), which keeps it out of the lists of her roles only. Found by the
    account's `ext_id`, or by `email` when Brevo may not know the account."""

    def perform(
        self, *, list_ids: list[int], ext_id: str | None = None, email: str | None = None
    ) -> None:
        if ext_id:
            contact = {"ext_id": ext_id}
            self.request(method="get_contact", identifier=ext_id)
        else:
            contact = {"email": email}
            self.request(method="get_contact", identifier=email, identifier_type="email_id")
        contact_list_ids = set(self.brevo_response_body.list_ids)
        if not contact_list_ids - set(list_ids):
            self.request(method="delete_contact", **contact)
            return
        for list_id in contact_list_ids & set(list_ids):
            self.request(method="remove_contact_from_list", **contact, list_id=list_id)
