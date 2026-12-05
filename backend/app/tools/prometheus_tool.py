from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.tools.base import BaseToolAdapter


class PromQLQueryInput(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    time_range_minutes: int = Field(default=15, ge=1, le=1440)


class PrometheusTool(BaseToolAdapter):
    """Read-only adapter for Prometheus instant and range queries."""

    name = "query_metrics"

    def __init__(self, base_url: str | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.base_url = (base_url or get_settings().prometheus_url).rstrip("/")

    async def _run(self, **kwargs: Any) -> dict[str, Any]:
        params = PromQLQueryInput.model_validate(kwargs)
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(
                f"{self.base_url}/api/v1/query",
                params={"query": params.query},
            )
            resp.raise_for_status()
            body = resp.json()
        results = body.get("data", {}).get("result", [])[:50]
        return {"query": params.query, "result_count": len(results), "series": results}

    async def detect_anomalies(self, service: str) -> dict[str, Any]:
        """Run standard availability, 5xx ratio, and latency checks for a service."""
        queries = {
            "up": f'up{{job="{service}"}}',
            "error_rate_5xx": (
                f'sum(rate(http_server_requests_seconds_count{{service="{service}",status=~"5.."}}[2m]))'
                f' / clamp_min(sum(rate(http_server_requests_seconds_count{{service="{service}"}}[2m])), 0.001)'
            ),
            "p95_latency": (
                f'histogram_quantile(0.95, sum by (le) (rate(http_server_requests_seconds_bucket{{service="{service}"}}[2m])))'
            ),
        }
        findings: dict[str, Any] = {}
        for metric_name, promql in queries.items():
            res = await self.execute(query=promql)
            findings[metric_name] = res.model_dump()
        return findings
