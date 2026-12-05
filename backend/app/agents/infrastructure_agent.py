import time
from datetime import UTC, datetime

from app.agents.schemas import AgentExecutionOutput, EvidenceItem
from app.tools.infrastructure_tool import InfrastructureTool


class InfrastructureAgent:
    """Inspects service and container health via the restricted infrastructure adapter."""

    name = "infrastructure_agent"
    system_prompt = (
        "You are the Infrastructure Agent. Inspect container status, health checks, and restarts "
        "using the restricted read-only infrastructure adapter."
    )

    def __init__(self, infra_tool: InfrastructureTool | None = None) -> None:
        self.infra_tool = infra_tool or InfrastructureTool()

    async def run(
        self, services: list[str], environment: str = "development"
    ) -> AgentExecutionOutput:
        start = time.perf_counter()
        evidence: list[EvidenceItem] = []
        findings: dict[str, object] = {}
        tool_calls = 0

        for svc in services[:4]:
            tool_calls += 1
            res = await self.infra_tool.execute(service=svc, environment=environment)
            findings[svc] = res.model_dump()
            if res.success and isinstance(res.data, dict):
                status = str(res.data.get("status", "unknown")).lower()
                if status in {"stopped", "exited", "unhealthy", "degraded", "down"}:
                    evidence.append(
                        EvidenceItem(
                            evidence_id=f"EV-INFRA-{svc}",
                            source_type="infrastructure",
                            service=svc,
                            summary=f"Container/service {svc} reported status={status}",
                            raw_excerpt=str(res.data)[:400],
                            observed_at=datetime.now(UTC).isoformat(),
                        )
                    )

        duration_ms = int((time.perf_counter() - start) * 1000)
        return AgentExecutionOutput(
            agent_name=self.name,
            summary=f"Inspected infrastructure health for {len(services)} service(s).",
            findings=findings,
            evidence=evidence,
            tool_calls_count=tool_calls,
            duration_ms=duration_ms,
        )
