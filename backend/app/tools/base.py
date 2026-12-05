import asyncio
import logging
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.redaction import redact_secrets

logger = logging.getLogger(__name__)


class ToolResult(BaseModel):
    """Standardized structured output returned by every agent tool."""

    tool_name: str
    success: bool
    data: Any = None
    error: str | None = None
    duration_ms: int = 0
    truncated: bool = False


class BaseToolAdapter(ABC):
    """Base adapter providing timeout enforcement, bounded retries, and redaction."""

    name: str = "base_tool"

    def __init__(
        self, timeout_seconds: float | None = None, max_retries: int | None = None
    ) -> None:
        settings = get_settings()
        self.timeout_seconds = timeout_seconds or settings.tool_timeout_seconds
        self.max_retries = max_retries if max_retries is not None else settings.tool_max_retries

    async def execute(self, **kwargs: Any) -> ToolResult:
        start = time.perf_counter()
        last_error: str | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with asyncio.timeout(self.timeout_seconds):
                    data = await self._run(**kwargs)
                duration_ms = int((time.perf_counter() - start) * 1000)
                return ToolResult(
                    tool_name=self.name, success=True, data=data, duration_ms=duration_ms
                )
            except TimeoutError:
                last_error = f"Tool {self.name} timed out after {self.timeout_seconds}s"
            except httpx.HTTPError as exc:
                last_error = redact_secrets(f"HTTP error in {self.name}: {exc}")
            except Exception as exc:
                last_error = redact_secrets(f"Unexpected error in {self.name}: {exc}")

            if attempt < self.max_retries:
                await asyncio.sleep(0.1 * (attempt + 1))

        duration_ms = int((time.perf_counter() - start) * 1000)
        logger.warning("Tool failed", extra={"tool": self.name, "error": last_error})
        return ToolResult(
            tool_name=self.name,
            success=False,
            error=last_error,
            duration_ms=duration_ms,
        )

    @abstractmethod
    async def _run(self, **kwargs: Any) -> Any:
        """Implement tool-specific logic."""
