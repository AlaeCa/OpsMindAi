from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.redaction import redact_secrets
from app.tools.base import BaseToolAdapter


class LokiQueryInput(BaseModel):
    service: str = Field(min_length=1, max_length=128)
    filter_expr: str = Field(default='|= "ERROR"', max_length=500)
    minutes: int = Field(default=15, ge=1, le=720)
    limit: int = Field(default=50, ge=1, le=200)


class LokiTool(BaseToolAdapter):
    """Read-only adapter for Loki LogQL queries with secret redaction."""

    name = "query_logs"

    def __init__(self, base_url: str | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.base_url = (base_url or get_settings().loki_url).rstrip("/")

    async def _run(self, **kwargs: Any) -> dict[str, Any]:
        params = LokiQueryInput.model_validate(kwargs)
        end = datetime.now(UTC)
        start = end - timedelta(minutes=params.minutes)
        logql = f'{{service="{params.service}"}} {params.filter_expr}'.strip()

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(
                f"{self.base_url}/loki/api/v1/query_range",
                params={
                    "query": logql,
                    "start": int(start.timestamp() * 1e9),
                    "end": int(end.timestamp() * 1e9),
                    "limit": params.limit,
                },
            )
            resp.raise_for_status()
            body = resp.json()

        entries: list[dict[str, str]] = []
        for stream in body.get("data", {}).get("result", []):
            for ts_ns, line in stream.get("values", []):
                entries.append({"timestamp": str(ts_ns), "line": redact_secrets(str(line))})
                if len(entries) >= params.limit:
                    break
        return {
            "service": params.service,
            "query": logql,
            "count": len(entries),
            "entries": entries,
        }
