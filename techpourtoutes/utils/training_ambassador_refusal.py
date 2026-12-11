"""Why a signed-in account may not take the ambassadorship from her account: shown on the
disabled button of `new_training_ambassador`, and by `new_training_ambassador_role` to whoever
the login sends there."""

from ..services.training_ambassador.sign_up_as_training_ambassador import NOT_A_PARTNER_SCHOOL

STUDENTS_ONLY = (
    "L'ambassadorat étudiant est réservé aux étudiantes. Vous êtes inscrite sur TechPourToutes en "
    "tant que professionnelle."
)


def refusal_reason(user):
    """The reason, said « tu » to a beneficiary; empty when she may take it."""
    if user.is_training_ambassador:
        reason = _request_reason(user)
        if reason:
            return reason
    elif not user.is_beneficiary:
        return STUDENTS_ONLY
    if not user.may_become_training_ambassador:
        return NOT_A_PARTNER_SCHOOL
    return ""


def _request_reason(user):
    """What her request became; nothing once rejected, since she may apply again."""
    Status = user.TrainingAmbassadorStatus
    status = user.training_ambassador_status
    if status == Status.PENDING:
        return (
            f"{'Ta' if user.is_beneficiary else 'Votre'} candidature pour devenir ambassadrice "
            "étudiante est en cours d'examen."
        )
    if status == Status.APPROVED:
        if user.is_beneficiary:
            return "Tu es déjà ambassadrice étudiante."
        return "Vous êtes déjà ambassadrice étudiante."
    return ""
