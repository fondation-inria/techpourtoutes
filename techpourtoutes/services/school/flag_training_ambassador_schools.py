from techpourtoutes.models import School
from techpourtoutes.utils.onisep import read_onisep_csv

from ..base import BaseService
from .flag_recommended_schools import FlagRecommendedSchools


class FlagTrainingAmbassadorSchools(BaseService):
    """Mark the schools the training ambassador form offers, from the curated id list.
    The list is the source of truth: a school dropped from it loses the flag, and an id
    with no row — most of them, when only the samples are imported — is simply inert."""

    FILENAME = FlagRecommendedSchools.SCHOOLS_FILENAME

    def perform(self) -> None:
        onisep_ids = [row["onisep_id"].strip() for row in read_onisep_csv(self.FILENAME)]
        eligible = School.objects.filter(onisep_id__in=onisep_ids, higher_ed=True).exclude(
            type__icontains="lycée"
        )
        School.objects.training_ambassador().exclude(id__in=eligible).update(
            training_ambassador_eligible=False
        )
        eligible.update(training_ambassador_eligible=True)
