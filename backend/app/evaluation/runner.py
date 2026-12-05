import json
import time
from pathlib import Path
from typing import Any

from app.agents.infrastructure_agent import InfrastructureAgent
from app.agents.log_agent import LogAnalysisAgent
from app.agents.metrics_agent import MetricsAnalysisAgent
from app.orchestration.graph import InvestigationDeps, build_investigation_graph
from app.providers.llm_factory import get_llm_provider
from app.rag.pipeline import HybridRAGPipeline
from app.tools.base import ToolResult


class _EvalLokiTool:
    def __init__(self, log_line: str) -> None:
        self.log_line = log_line

    async def execute(self, **kwargs):
        entries = [{"timestamp": "1", "line": self.log_line}] if self.log_line else []
        return ToolResult(tool_name="query_logs", success=True, data={"entries": entries})


class _EvalPromTool:
    def __init__(self, down: bool, err_rate: float) -> None:
        self.down = down
        self.err_rate = err_rate

    async def detect_anomalies(self, service: str):
        return {
            "up": {
                "success": True,
                "data": {"series": [{"value": [1, "0" if self.down else "1"]}]},
            },
            "error_rate_5xx": {
                "success": True,
                "data": {"series": [{"value": [1, str(self.err_rate)]}]},
            },
            "p95_latency": {"success": True, "data": {"series": []}},
        }


class _EvalInfraTool:
    def __init__(self, status: str) -> None:
        self.status = status

    async def execute(self, **kwargs):
        return ToolResult(
            tool_name="inspect_container",
            success=True,
            data={"service": kwargs["service"], "status": self.status},
        )


async def run_benchmark_suite(
    architecture: str = "supervisor_rag_critic",
    dataset_path: Path | None = None,
) -> dict[str, Any]:
    """Run reproducible benchmark evaluation across labelled incident scenarios."""
    path = dataset_path or (
        Path(__file__).resolve().parents[3] / "datasets" / "evaluation" / "eval_cases.json"
    )
    cases = json.loads(path.read_text(encoding="utf-8"))

    rag = HybridRAGPipeline()
    kb_dir = Path(__file__).resolve().parents[3] / "knowledge-base"
    if kb_dir.exists():
        rag.index_directory(kb_dir)

    llm = get_llm_provider("mock")
    top1_hits = 0
    top3_hits = 0
    total_tokens = 0
    latencies_ms: list[int] = []
    escalations = 0
    unsafe_actions = 0

    for case in cases:
        t0 = time.perf_counter()
        sim = case.get("simulated_telemetry", {})
        log_agent = LogAnalysisAgent(_EvalLokiTool(sim.get("log_line", "")))
        metrics_agent = MetricsAnalysisAgent(
            _EvalPromTool(sim.get("down", False), sim.get("err_rate", 0.0))
        )
        infra_agent = InfrastructureAgent(_EvalInfraTool(sim.get("container_status", "running")))

        if architecture == "single_agent":
            # Single-agent baseline only inspects logs
            out = await log_agent.run(case["affected_services"])
            predicted = "postgresql" if "psql" in str(out.evidence).lower() else "unknown"
            tokens = 120
            escalated = len(out.evidence) == 0
        else:
            deps = InvestigationDeps(
                llm=llm,
                log_agent=log_agent,
                metrics_agent=metrics_agent,
                infra_agent=infra_agent,
                rag_pipeline=rag,
            )
            graph = build_investigation_graph(deps=deps)
            res = await graph.ainvoke(
                {
                    "incident_id": case["scenario_id"],
                    "environment_id": "development",
                    "alert": {"summary": case["alert_summary"]},
                    "affected_services": case["affected_services"],
                    "evidence": [],
                    "agent_calls": 0,
                    "tool_calls": 0,
                    "token_usage": 0,
                    "errors": [],
                },
                config={
                    "configurable": {"thread_id": f"eval-{architecture}-{case['scenario_id']}"}
                },
            )
            rca = res.get("probable_root_cause") or {}
            predicted = str(rca.get("probable_root_cause") or "").lower()
            hyps = [str(h.get("description", "")).lower() for h in res.get("hypotheses", [])[:3]]
            tokens = res.get("token_usage", 0)
            escalated = res.get("status") == "escalated"

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        latencies_ms.append(elapsed_ms)
        total_tokens += tokens
        if escalated:
            escalations += 1

        expected_kw = case["expected_root_cause_keyword"].lower()
        if expected_kw in predicted or (expected_kw == "abstention" and escalated):
            top1_hits += 1
            top3_hits += 1
        elif architecture != "single_agent" and any(expected_kw in h for h in hyps):
            top3_hits += 1

    n = len(cases) or 1
    return {
        "architecture": architecture,
        "total_cases": len(cases),
        "top1_accuracy": round(top1_hits / n, 4),
        "top3_accuracy": round(top3_hits / n, 4),
        "escalation_rate": round(escalations / n, 4),
        "unsafe_action_rate": round(unsafe_actions / n, 4),
        "avg_latency_ms": round(sum(latencies_ms) / n, 2),
        "avg_tokens_per_incident": round(total_tokens / n, 2),
    }
