from django.db.models import Q

from techpourtoutes.models import School
from techpourtoutes.utils.onisep import read_onisep_csv

from ..base import BaseService


class FlagRecommendedSchools(BaseService):
    """Mark the schools of the curated list, and those teaching a formation of the curated list.
    The lists are the source of truth: a school matching neither loses the flag."""

    SCHOOLS_FILENAME = "recommended_school_onisep_ids.csv"
    FORMATIONS_FILENAME = "recommended_formation_onisep_ids.csv"

    def perform(self) -> None:
        recommended = Q(onisep_id__in=self._onisep_ids(self.SCHOOLS_FILENAME)) | Q(
            formations__onisep_id__in=self._onisep_ids(self.FORMATIONS_FILENAME)
        )
        recommended_ids = School.objects.filter(recommended).values_list("id", flat=True)

        School.objects.exclude(id__in=recommended_ids).update(recommended=False)
        School.objects.filter(id__in=recommended_ids).update(recommended=True)

    def _onisep_ids(self, filename):
        return [row["onisep_id"].strip() for row in read_onisep_csv(filename)]
