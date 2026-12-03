from techpourtoutes.models import Pro, TrainingExperience
from techpourtoutes.services.jobirl_api.base_service import JobirlApiBaseService

# Any other structure type, or none at all, means she is working.
SITUATION_PRO_MAPPING = {
    Pro.StructureType.RETIRED: "retraite",
    Pro.StructureType.JOBLESS: "chomeur",
}

# Jobirl "secteurs_activites" identifier sent for every mentor registration.
JOBIRL_SECTOR_ID = "75851"

# Every beneficiary's "filière" is registered as "Générale" until Jobirl needs otherwise.
BENEFICIARY_FILIERE = "Générale"


class RegisterUserOnJobirl(JobirlApiBaseService):
    def perform(self, *, profile, is_pro=False) -> None:
        data = self._common_data(profile.user)
        data.update(self._pro_data(profile) if is_pro else self._beneficiary_data(profile))

        self.request(
            method="post",
            path="user_register",
            data=data,
        )

        self.user_id = self.jobirl_response_body["id"]
        self.token = self.jobirl_response_body["token"]

    def _common_data(self, user) -> dict:
        mobile = "".join(c for c in user.phone.as_national if c.isdigit()) if user.phone else ""
        return {
            "choix": "projet",
            "secteurs_activites": JOBIRL_SECTOR_ID,
            "civilite": user.civility,
            "prenom": user.first_name,
            "nom": user.last_name,
            "email": user.email,
            "mobile": mobile,
            "cp": user.postal_code,
        }

    def _pro_data(self, pro) -> dict:
        data = {
            "jobirl_profil": "pro",
            "mentorat_profil": "mentor",
            "situation_pro": SITUATION_PRO_MAPPING.get(pro.structure_type, "actif"),
            "poste": pro.job_title,
        }
        if pro.structure_type not in Pro.WITHOUT_STRUCTURE:
            data["nom_structure"] = pro.structure_name
        return data

    def _beneficiary_data(self, beneficiary) -> dict:
        experience = beneficiary.user.training_experiences.first()
        is_secondary = experience.level in TrainingExperience.SECONDARY_LEVELS
        level_field = "classe" if is_secondary else "niveau_etudes"
        formation_code_onisep = (
            experience.formation.onisep_id if experience.formation else "Inconnu"
        )
        data = {
            "jobirl_profil": "jeune",
            "mentorat_profil": "aide",
            "bdate": beneficiary.birth_date.isoformat(),
            "profil_jeune": "lyceenne" if is_secondary else "etudiante",
            "cp": (
                experience.school.postal_code
                if experience.school
                else beneficiary.user.postal_code
            ),
            "filiere": BENEFICIARY_FILIERE,
            "etablissement": experience.school_label,
            "formation": experience.formation_label,
            "formation_code_onisep": formation_code_onisep,
            level_field: experience.get_level_display(),
        }
        if beneficiary.has_legal_representative_authorization:
            data["email_tuteur"] = (
                beneficiary.legal_representative_authorization.legal_representative_email
            )
        if experience.school and experience.school.uai:
            data["etablissement_code_uai_onisep"] = experience.school.uai
        return data
