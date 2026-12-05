from pathlib import Path

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.agents.infrastructure_agent import InfrastructureAgent
from app.agents.log_agent import LogAnalysisAgent
from app.agents.metrics_agent import MetricsAnalysisAgent
from app.agents.verification_agent import VerificationAgent
from app.orchestration.graph import InvestigationDeps, build_investigation_graph
from app.rag.ingestion import build_chunks_from_text
from app.rag.pipeline import HybridRAGPipeline
from app.tools.base import ToolResult


class _FakeLoki:
    def __init__(self, entries=None):
        self._entries = (
            entries
            if entries is not None
            else [
                {
                    "timestamp": "1",
                    "line": "ERROR PSQLException: Connection to postgres-lab:5432 refused",
                }
            ]
        )

    async def execute(self, **kwargs):
        return ToolResult(tool_name="query_logs", success=True, data={"entries": self._entries})


class _FakeProm:
    def __init__(self, down=True):
        self.down = down

    async def detect_anomalies(self, service: str):
        return {
            "up": {
                "success": True,
                "data": {"series": [{"value": [1, "0" if self.down else "1"]}]},
            },
            "error_rate_5xx": {
                "success": True,
                "data": {"series": [{"value": [1, "0.87" if self.down else "0.0"]}]},
            },
            "p95_latency": {"success": True, "data": {"series": []}},
        }


class _FakeInfra:
    def __init__(self, status="exited"):
        self.status = status

    async def execute(self, **kwargs):
        return ToolResult(
            tool_name="inspect_container",
            success=True,
            data={"service": kwargs["service"], "status": self.status},
        )


def test_rag_hybrid_search_deduplication_and_unverified_filter():
    rag = HybridRAGPipeline()
    kb_dir = Path(__file__).resolve().parents[3] / "knowledge-base"
    count = rag.index_directory(kb_dir)
    assert count >= 3

    # Duplicate chunk should not increase index count
    dup_chunks = build_chunks_from_text(
        document_id="unverified-inc",
        title="Unverified",
        content="Some unverified incident",
        source_type="historical_incident",
        verified=False,
    )
    assert dup_chunks == []

    results = rag.search("PostgreSQL connection refused chauffeur-service", top_k=2)
    assert len(results) >= 1
    assert any(
        "postgresql" in r.document_id.lower() or "inc-2026-001" in r.document_id.lower()
        for r in results
    )
    assert results[0].safe_content.startswith("[UNTRUSTED_DATA")


@pytest.mark.asyncio
async def test_langgraph_parallel_investigation_hitl_pause_and_resume():
    rag = HybridRAGPipeline()
    rag.index_directory(Path(__file__).resolve().parents[3] / "knowledge-base")

    executed_plans = []

    async def fake_executor(plan: dict, env: str) -> dict:
        executed_plans.append((plan, env))
        return {"status": "success", "action": "start_service", "target": "postgres-lab"}

    verify_infra = _FakeInfra(status="running")
    verify_prom = _FakeProm(down=False)

    deps = InvestigationDeps(
        log_agent=LogAnalysisAgent(_FakeLoki()),
        metrics_agent=MetricsAnalysisAgent(_FakeProm(down=True)),
        infra_agent=InfrastructureAgent(_FakeInfra(status="exited")),
        rag_pipeline=rag,
        verification_agent=VerificationAgent(infra_tool=verify_infra, prometheus_tool=verify_prom),
        executor_fn=fake_executor,
    )
    graph = build_investigation_graph(deps=deps, checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "thread-inc-001"}}

    initial_state = {
        "incident_id": "INC-001",
        "environment_id": "development",
        "alert": {"summary": "PostgreSQL unavailable on chauffeur-service"},
        "severity": "critical",
        "affected_services": ["chauffeur-service", "postgres-lab"],
        "evidence": [],
        "agent_calls": 0,
        "tool_calls": 0,
        "token_usage": 0,
        "errors": [],
    }

    paused = await graph.ainvoke(initial_state, config=config)
    assert "__interrupt__" in paused
    assert paused["policy_validation"]["passed"] is True

    resumed = await graph.ainvoke(Command(resume={"decision": "approved"}), config=config)
    assert resumed["status"] == "resolved"
    assert resumed["verification_result"]["recovered"] is True
    assert resumed["final_report"]["incident_id"] == "INC-001"
    assert len(executed_plans) == 1


@pytest.mark.asyncio
async def test_langgraph_escalates_when_evidence_insufficient_and_budget_exhausted():
    deps = InvestigationDeps(
        log_agent=LogAnalysisAgent(_FakeLoki(entries=[])),
        metrics_agent=MetricsAnalysisAgent(_FakeProm(down=False)),
        infra_agent=InfrastructureAgent(_FakeInfra(status="running")),
    )
    graph = build_investigation_graph(deps=deps, checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": "thread-inc-empty"}}

    result = await graph.ainvoke(
        {
            "incident_id": "INC-EMPTY",
            "environment_id": "development",
            "alert": {"summary": "Unknown anomaly"},
            "affected_services": ["unknown-svc"],
            "evidence": [],
            "agent_calls": 0,
            "tool_calls": 0,
            "token_usage": 0,
            "errors": [],
        },
        config=config,
    )
    assert result["status"] == "escalated"
    assert result["investigation_attempts"] == 3
    assert result["final_report"]["status"] == "escalated"
