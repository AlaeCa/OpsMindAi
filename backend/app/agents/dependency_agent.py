import time
from datetime import UTC, datetime

from app.agents.schemas import AgentExecutionOutput, EvidenceItem
from app.tools.tracing_tool import TracingTool


class DependencyAgent:
    """Investigates service dependency topology and distributed traces."""

    name = "dependency_agent"
    system_prompt = (
        "You are the Dependency Analysis Agent. Map upstream/downstream dependencies and inspect "
        "distributed trace latencies to isolate cascading failures."
    )

    def __init__(self, tracing_tool: TracingTool | None = None) -> None:
        self.tracing_tool = tracing_tool or TracingTool()

    async def run(self, services: list[str]) -> AgentExecutionOutput:
        start = time.perf_counter()
        evidence: list[EvidenceItem] = []
        findings: dict[str, object] = {}
        discovered_deps: set[str] = set()
        tool_calls = 0

        for svc in services[:4]:
            tool_calls += 1
            res = await self.tracing_tool.execute(service=svc)
            findings[svc] = res.model_dump()
            if res.success and isinstance(res.data, dict):
                deps = res.data.get("downstream_dependencies", [])
                discovered_deps.update(deps)
                if deps:
                    evidence.append(
                        EvidenceItem(
                            evidence_id=f"EV-DEP-{svc}",
                            source_type="tracing",
                            service=svc,
                            summary=f"{svc} depends on {', '.join(deps)}",
                            raw_excerpt=str(res.data)[:300],
                            observed_at=datetime.now(UTC).isoformat(),
                        )
                    )

        duration_ms = int((time.perf_counter() - start) * 1000)
        return AgentExecutionOutput(
            agent_name=self.name,
            summary=f"Mapped dependencies ({len(discovered_deps)} downstream).",
            findings={"services": findings, "downstream_targets": sorted(discovered_deps)},
            evidence=evidence,
            tool_calls_count=tool_calls,
            duration_ms=duration_ms,
        )
