from django.conf import settings

from techpourtoutes.clients.base import BaseClient


class JobirlClient(BaseClient):
    def __init__(self):
        super().__init__(
            base_url=f"{settings.JOBIRL_URL}/techpourtoutes/api",
            headers={
                "Authorization": f"Bearer Bearer: {settings.JOBIRL_API_KEY}",
                # Jobirl's server answers 403 to curl, python-requests and python-httpx
                "User-Agent": "TechPourToutes",
            },
        )
