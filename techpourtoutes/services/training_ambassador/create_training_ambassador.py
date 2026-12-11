from django.db import transaction
from django.utils import timezone

from ...mailers import AuthMailer, ConsortiumMailer, TrainingAmbassadorMailer
from ...models import TrainingAmbassador
from ...tasks import send_beneficiary_welcome_email_task
from ...utils.missing_record import report_missing_record
from ..base import BaseService
from ..beneficiary.upsert_beneficiary import WELCOME_EMAIL_DELAY_SECONDS


class CreateTrainingAmbassador(BaseService):
    """The account of a student who signed up to represent her partner school. A girl of 15 to 25
    joins the club as well."""

    def perform(self, *, identity, studies_form):
        self.training_ambassador = TrainingAmbassador(
            username=identity["email"],
            email=identity["email"],
            civility=identity["civility"],
            first_name=identity["first_name"],
            last_name=identity["last_name"],
            brevo_sync_enabled=identity["newsletter_consent"],
            manifesto_signed_at=timezone.now(),
            birth_date=studies_form.cleaned_data["birth_date"],
            phone=studies_form.cleaned_data["phone"],
        )
        self.training_ambassador.is_beneficiary = self.training_ambassador.qualifies_as_beneficiary
        with transaction.atomic():
            self.training_ambassador.save()
            training_experience = studies_form.save(self.training_ambassador)
        report_missing_record(studies_form, self.training_ambassador)
        self._mail(training_experience)

    def _mail(self, training_experience):
        AuthMailer.login_code(
            user=self.training_ambassador, code=self.training_ambassador.issue_login_code()
        )
        ConsortiumMailer.training_ambassador_signed_up(
            training_ambassador=self.training_ambassador, training_experience=training_experience
        )
        TrainingAmbassadorMailer.welcome(training_ambassador=self.training_ambassador)
        if self.training_ambassador.is_beneficiary:
            send_beneficiary_welcome_email_task.apply_async(
                kwargs={"beneficiary_pk": str(self.training_ambassador.pk)},
                countdown=WELCOME_EMAIL_DELAY_SECONDS,
            )
