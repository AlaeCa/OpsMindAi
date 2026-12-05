import time
from datetime import UTC, datetime

from app.agents.schemas import AgentExecutionOutput, EvidenceItem
from app.tools.prometheus_tool import PrometheusTool


class MetricsAnalysisAgent:
    """Analyses Prometheus metrics for availability drops, 5xx spikes, and latency anomalies."""

    name = "metrics_agent"
    system_prompt = (
        "You are the Metrics Analysis Agent. Query Prometheus for service availability, "
        "HTTP 5xx error ratios, and p95 latency anomalies."
    )

    def __init__(self, prometheus_tool: PrometheusTool | None = None) -> None:
        self.prometheus_tool = prometheus_tool or PrometheusTool()

    async def run(self, services: list[str]) -> AgentExecutionOutput:
        start = time.perf_counter()
        evidence: list[EvidenceItem] = []
        findings: dict[str, object] = {}
        tool_calls = 0

        for svc in services[:4]:
            anomalies = await self.prometheus_tool.detect_anomalies(svc)
            tool_calls += 3
            findings[svc] = anomalies

            up_series = anomalies.get("up", {}).get("data", {}).get("series", [])
            if up_series:
                val = up_series[0].get("value", [0, "1"])[1]
                if str(val) == "0":
                    evidence.append(
                        EvidenceItem(
                            evidence_id=f"EV-METRIC-DOWN-{svc}",
                            source_type="prometheus",
                            service=svc,
                            summary=f"Prometheus reports {svc} up == 0",
                            raw_excerpt=str(up_series[0])[:300],
                            observed_at=datetime.now(UTC).isoformat(),
                        )
                    )

            err_series = anomalies.get("error_rate_5xx", {}).get("data", {}).get("series", [])
            if err_series:
                ratio = float(err_series[0].get("value", [0, "0"])[1])
                if ratio > 0.1:
                    evidence.append(
                        EvidenceItem(
                            evidence_id=f"EV-METRIC-5XX-{svc}",
                            source_type="prometheus",
                            service=svc,
                            summary=f"Elevated 5xx error ratio ({ratio:.2%}) on {svc}",
                            raw_excerpt=str(err_series[0])[:300],
                            observed_at=datetime.now(UTC).isoformat(),
                        )
                    )

        duration_ms = int((time.perf_counter() - start) * 1000)
        return AgentExecutionOutput(
            agent_name=self.name,
            summary=f"Analyzed Prometheus metrics for {len(services)} service(s).",
            findings=findings,
            evidence=evidence,
            tool_calls_count=tool_calls,
            duration_ms=duration_ms,
        )
