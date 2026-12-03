from django.utils import timezone

from .base_service import N8nApiBaseService


class NotifyWorkshopRequest(N8nApiBaseService):
    def perform(self, *, pro, ateliers, remark, structure_uai):
        self.request(
            method="notify_workshop_request",
            payload={
                "type_atelier": ateliers,
                "civilite": pro.user.civility,
                "prenom": pro.user.first_name,
                "nom": pro.user.last_name,
                "email": pro.user.email,
                "etablissement": pro.structure_name,
                "code_postal": pro.user.postal_code,
                "identifiant_etablissement": structure_uai,
                "fonction": pro.job_title,
                "remarque": remark,
                "timestamp": timezone.now().isoformat(),
            },
        )
