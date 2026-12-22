from django.conf import settings

from techpourtoutes.services.base import BaseService
from techpourtoutes.services.brevo_api.fetch_contact import FetchBrevoContact
from techpourtoutes.services.brevo_api.mappings import (
    brevo_attributes_for_manifeste_signatory,
    with_unmanaged_types,
)
from techpourtoutes.services.brevo_api.update_contact import UpdateBrevoContact
from techpourtoutes.services.brevo_api.upsert_contact import UpsertBrevoContact


class UpsertManifesteSignatory(BaseService):
    def perform(self, *, first_name, last_name, email, structure_name) -> None:
        if not settings.BREVO_MANIFESTE_LIST_ID:
            return
        attributes = brevo_attributes_for_manifeste_signatory(
            first_name=first_name,
            last_name=last_name,
            email=email,
            structure_name=structure_name,
        )
        on_file = FetchBrevoContact(identifier=email, identifier_type="email_id")
        if on_file.failure:
            self.fail_with_errors(on_file)
        if on_file.contact:
            result = UpdateBrevoContact(
                identifier=email,
                identifier_type="email_id",
                list_id=settings.BREVO_MANIFESTE_LIST_ID,
                attributes=with_unmanaged_types(attributes, on_file.contact),
            )
        else:
            result = UpsertBrevoContact(
                list_ids=[settings.BREVO_MANIFESTE_LIST_ID], attributes=attributes
            )
        if result.failure:
            self.fail_with_errors(result)
