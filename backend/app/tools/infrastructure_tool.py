from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.tools.base import BaseToolAdapter


class InfraInspectInput(BaseModel):
    service: str = Field(min_length=1, max_length=128)
    environment: str = Field(default="development", max_length=64)


class InfrastructureTool(BaseToolAdapter):
    """Read-only adapter querying the isolated infrastructure adapter (never Docker socket)."""

    name = "inspect_container"

    def __init__(
        self, base_url: str | None = None, token: str | None = None, **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        settings = get_settings()
        self.base_url = (base_url or settings.infrastructure_adapter_url).rstrip("/")
        self.token = token or settings.executor_service_token

    async def _run(self, **kwargs: Any) -> dict[str, Any]:
        params = InfraInspectInput.model_validate(kwargs)
        headers = {"X-Service-Token": self.token}
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(
                f"{self.base_url}/services/{params.service}/status",
                params={"environment": params.environment},
                headers=headers,
            )
            resp.raise_for_status()
            return resp.json()
