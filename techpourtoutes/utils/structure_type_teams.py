"""One team per type of structure: it is told about what the pros of that type ask for or
propose, and moderates their events. Training ambassadors have no structure: their events go to
their own team. Each team is a list of addresses from the environment."""

from django.conf import settings

from ..models.structure_type import StructureType


def recipients_for(structure_type):
    """The team following `structure_type`; a type never given still reaches the coalition's
    general address rather than nobody."""
    return _teams().get(structure_type, ["agir@techpourtoutes.io"])


def event_team_for(author):
    """The team told about her events, which moderates them."""
    if author.is_training_ambassador:
        return settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS
    return recipients_for(author.structure_type)


def follows_training_ambassadors(email):
    return _lists(settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS, email)


def structure_types_followed_by(email):
    """The types of structure whose team lists `email`. A pro who never gave hers is left to
    the superusers."""
    return [structure_type for structure_type, team in _teams().items() if _lists(team, email)]


def moderates_school_open_houses(email):
    """The open houses imported from Onisep have no author to be followed through: they are
    left to the team of the higher-ed pros."""
    return _lists(settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS, email)


def _teams():
    return {
        StructureType.ASSOCIATION: settings.COALITION_ASSOCIATION_RECIPIENTS,
        StructureType.HIGHER_ED: settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS,
        StructureType.SCHOOL: settings.COALITION_SCHOOL_RECIPIENTS,
        StructureType.COMPANY: settings.COALITION_WORK_AMBASSADOR_RECIPIENTS,
        StructureType.PUBLIC_INSTITUTION: settings.COALITION_PUBLIC_INSTITUTION_RECIPIENTS,
        StructureType.RETIRED: settings.COALITION_WORK_AMBASSADOR_RECIPIENTS,
        StructureType.JOBLESS: settings.COALITION_WORK_AMBASSADOR_RECIPIENTS,
    }


def _lists(team, email):
    return email.lower() in (address.lower() for address in team)
