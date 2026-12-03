from ..base import BaseService
from ..jobirl_api.register_user import RegisterUserOnJobirl


class CreateMentoree(BaseService):
    def perform(self, *, beneficiary):
        result = RegisterUserOnJobirl(profile=beneficiary, is_pro=False)
        if result.failure:
            self.fail_with_errors(result)
        beneficiary.user.jobirl_user_id = result.user_id
        beneficiary.user.jobirl_user_token = result.token
        beneficiary.save()
