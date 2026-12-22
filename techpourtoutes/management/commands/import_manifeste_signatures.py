from django import forms
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ...forms import ManifesteSignatureForm
from ...models import ManifesteSignature, User
from ...services.brevo_api.fetch_list_contacts import FetchBrevoListContacts
from ...services.brevo_api.mappings import (
    FIELD_TO_BREVO_ATTR,
    brevo_types_for_manifeste_signatory,
    with_unmanaged_types,
)
from ...services.brevo_api.update_contact import UpdateBrevoContact
from ...services.contact.unsubscribe_manifeste_signatory import UnsubscribeManifesteSignatory

# TODO: once run in production, delete this command, its tests, and what it alone uses:
# `FetchBrevoListContacts` and `BrevoClient.get_contacts_from_list`.


class PastSignatureForm(ManifesteSignatureForm):
    signed_at = forms.DateTimeField()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Nobody was asked back then.
        del self.fields["data_policy_accepted"]

    @classmethod
    def from_contact(cls, contact):
        return cls(
            data={
                "email": contact.email,
                "signed_at": contact.created_at,
                **{
                    field: getattr(contact.attributes, FIELD_TO_BREVO_ATTR[field], None)
                    for field in ("first_name", "last_name", "structure_name")
                },
            }
        )

    def save(self):
        super().save()
        # `created_at` is always set to now on creation. The earliest signature is the one kept.
        signed_at = self.cleaned_data["signed_at"]
        ManifesteSignature.objects.filter(
            email=self.cleaned_data["email"], created_at__gt=signed_at
        ).update(created_at=signed_at)


class Command(BaseCommand):
    help = (
        "Import the manifeste signatures only Brevo held, from its manifeste list. With "
        "BREVO_SYNC_ENABLED, then correct the types of these contacts in Brevo and unsubscribe "
        "those who created an account since without the newsletter. To run once after the "
        "deployment; running it again creates no duplicate."
    )

    def handle(self, *args, **options):
        if not settings.BREVO_MANIFESTE_LIST_ID:
            raise CommandError("BREVO_MANIFESTE_LIST_ID n'est pas défini.")
        result = FetchBrevoListContacts(list_id=settings.BREVO_MANIFESTE_LIST_ID)
        if result.failure:
            raise CommandError(", ".join(result.errors))

        imported, incomplete = [], []
        for contact in result.contacts:
            form = PastSignatureForm.from_contact(contact)
            if form.is_valid():
                form.save()
                imported.append((contact, form))
            else:
                incomplete.append((contact, form))

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(imported)} contact(s) importé(s), "
                f"{ManifesteSignature.objects.count()} signature(s) en base."
            )
        )
        if incomplete:
            self._report(incomplete)
        if settings.BREVO_SYNC_ENABLED:
            self._send_back(imported)

    def _send_back(self, imported):
        errors, unsubscribed = [], 0
        for contact, form in imported:
            email = form.cleaned_data["email"]
            results = [self._correct_types(contact, email)]
            if self._declined_the_newsletter_since(email, form.cleaned_data["signed_at"]):
                results.append(UnsubscribeManifesteSignatory(email=email))
                unsubscribed += results[-1].success
            errors += [f"  {contact.id} : {error}" for r in results for error in r.errors]
        self.stdout.write(
            self.style.SUCCESS(
                f"{len(imported)} contact(s) renvoyé(s) à Brevo, "
                f"dont {unsubscribed} désinscrite(s)."
            )
        )
        if errors:
            raise CommandError("\n".join(["Refusé par Brevo :", *errors]))

    def _correct_types(self, contact, email):
        """They were all typed as pros: only their types are sent, the rest is left as it is."""
        return UpdateBrevoContact(
            identifier=email,
            identifier_type="email_id",
            list_id=settings.BREVO_MANIFESTE_LIST_ID,
            attributes=with_unmanaged_types(
                brevo_types_for_manifeste_signatory(email=email), contact
            ),
        )

    def _declined_the_newsletter_since(self, email, signed_at):
        """Her latest choice prevails: an account older than her signature says nothing."""
        return User.objects.filter(
            email=email, brevo_sync_enabled=False, created_at__gt=signed_at
        ).exists()

    def _report(self, incomplete):
        """Names the contacts by their id in Brevo, never their address: this ends up in logs."""
        self.stdout.write(
            self.style.WARNING(
                f"{len(incomplete)} contact(s) laissé(s) de côté, à compléter dans Brevo avant "
                "de relancer la commande :"
            )
        )
        for contact, form in incomplete:
            fields = ", ".join(FIELD_TO_BREVO_ATTR.get(field, field) for field in form.errors)
            self.stdout.write(f"  {contact.id} ({fields})")
