from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.tools.base import BaseToolAdapter

DEFAULT_LAB_DEPENDENCIES: dict[str, list[str]] = {
    "api-gateway": ["delivery-service"],
    "delivery-service": ["chauffeur-service", "redis-lab"],
    "chauffeur-service": ["postgres-lab"],
    "postgres-lab": [],
    "redis-lab": [],
}


class TraceQueryInput(BaseModel):
    service: str = Field(min_length=1, max_length=128)
    limit: int = Field(default=10, ge=1, le=50)


class TracingTool(BaseToolAdapter):
    """Read-only adapter for Tempo distributed traces and service dependency graph."""

    name = "query_traces"

    def __init__(self, base_url: str | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.base_url = (base_url or get_settings().tempo_url).rstrip("/")

    async def _run(self, **kwargs: Any) -> dict[str, Any]:
        params = TraceQueryInput.model_validate(kwargs)
        dependencies = DEFAULT_LAB_DEPENDENCIES.get(params.service, [])
        traces: list[dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    f"{self.base_url}/api/search",
                    params={
                        "q": f'{{resource.service.name="{params.service}"}}',
                        "limit": params.limit,
                    },
                )
                if resp.status_code == 200:
                    traces = resp.json().get("traces", [])[: params.limit]
        except httpx.HTTPError:
            # Tempo profile is optional; return dependency topology even if Tempo is offline
            traces = []

        return {
            "service": params.service,
            "downstream_dependencies": dependencies,
            "trace_count": len(traces),
            "traces": traces,
        }
