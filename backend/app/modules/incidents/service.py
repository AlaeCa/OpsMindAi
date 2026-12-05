import asyncio
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import (
    AgentRun,
    Evidence,
    Incident,
    IncidentReport,
    InvestigationRun,
    RemediationActionModel,
    RemediationPlanModel,
    RootCauseHypothesisModel,
)
from app.orchestration.graph import InvestigationDeps, build_investigation_graph
from app.rag.pipeline import HybridRAGPipeline

# Shared in-process checkpointer and SSE event subscribers for live streaming
_CHECKPOINTER = MemorySaver()
_EVENT_QUEUES: dict[str, list[asyncio.Queue[dict[str, Any]]]] = defaultdict(list)


def publish_incident_event(incident_id: str, event_type: str, data: dict[str, Any]) -> None:
    payload = {
        "event_id": f"{incident_id}-{int(datetime.now(UTC).timestamp() * 1000)}",
        "incident_id": incident_id,
        "event_type": event_type,
        "timestamp": datetime.now(UTC).isoformat(),
        "data": data,
    }
    for q in _EVENT_QUEUES.get(incident_id, []):
        q.put_nowait(payload)


def subscribe_incident_events(incident_id: str) -> asyncio.Queue[dict[str, Any]]:
    q: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    _EVENT_QUEUES[incident_id].append(q)
    return q


def unsubscribe_incident_events(incident_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
    if incident_id in _EVENT_QUEUES and q in _EVENT_QUEUES[incident_id]:
        _EVENT_QUEUES[incident_id].remove(q)


def _build_rag() -> HybridRAGPipeline:
    rag = HybridRAGPipeline()
    kb_dir = Path(__file__).resolve().parents[4] / "knowledge-base"
    if kb_dir.exists():
        rag.index_directory(kb_dir)
    return rag


async def run_incident_investigation(
    db: AsyncSession,
    incident_id: str,
    environment_name: str = "development",
    affected_services: list[str] | None = None,
) -> dict[str, Any]:
    """Execute the LangGraph investigation workflow and persist results to PostgreSQL/SQLite."""
    res = await db.execute(select(Incident).where(Incident.id == incident_id))
    incident = res.scalar_one_or_none()
    if not incident:
        raise ValueError(f"Incident {incident_id} not found")

    incident.status = "investigating"
    thread_id = f"thread-{incident.id}"
    inv_run = InvestigationRun(incident_id=incident.id, thread_id=thread_id, status="running")
    db.add(inv_run)
    await db.flush()
    publish_incident_event(incident.id, "investigation.started", {"investigation_id": inv_run.id})

    deps = InvestigationDeps(rag_pipeline=_build_rag())
    graph = build_investigation_graph(deps=deps, checkpointer=_CHECKPOINTER)
    services = affected_services or ["chauffeur-service", "postgres-lab"]

    result = await graph.ainvoke(
        {
            "incident_id": incident.id,
            "environment_id": environment_name,
            "alert": {"summary": incident.summary or incident.title},
            "severity": incident.severity,
            "affected_services": services,
            "evidence": [],
            "agent_calls": 0,
            "tool_calls": 0,
            "token_usage": 0,
            "errors": [],
        },
        config={"configurable": {"thread_id": thread_id}},
    )

    # Persist AgentRun summary, Evidence, Hypotheses, RemediationPlan, Report
    for agent_name in [
        "supervisor",
        "log_agent",
        "metrics_agent",
        "infrastructure_agent",
        "dependency_agent",
        "knowledge_agent",
        "root_cause",
        "critic",
    ]:
        db.add(
            AgentRun(
                investigation_run_id=inv_run.id,
                agent_type=agent_name,
                status="completed",
                output_summary=f"Completed {agent_name}",
            )
        )

    for ev in result.get("evidence", []):
        db.add(
            Evidence(
                incident_id=incident.id,
                source_type=ev.get("source_type", "unknown"),
                service=ev.get("service", ""),
                content=f"{ev.get('summary', '')}\n{ev.get('raw_excerpt', '')}",
            )
        )

    for hyp in result.get("hypotheses", []):
        db.add(
            RootCauseHypothesisModel(
                incident_id=incident.id,
                description=hyp.get("description", ""),
                confidence=float(hyp.get("confidence", 0.0)),
                evidence_references=hyp.get("supporting_evidence", []),
            )
        )

    if "__interrupt__" in result and result.get("remediation_plan"):
        plan_dict = result["remediation_plan"]
        policy_val = result.get("policy_validation", {})
        plan_row = RemediationPlanModel(
            incident_id=incident.id,
            version=int(policy_val.get("plan_version", 1)),
            risk_level=plan_dict.get("risk_level", "medium"),
            plan_hash=policy_val.get("plan_hash", ""),
            plan_payload=plan_dict,
            status="pending_approval",
        )
        db.add(plan_row)
        await db.flush()
        for idx, act in enumerate(plan_dict.get("actions", [])):
            db.add(
                RemediationActionModel(
                    plan_id=plan_row.id,
                    action_type=act.get("action_type", "request_manual_fix"),
                    target=act.get("target_service", ""),
                    parameters={},
                    idempotency_key=f"{plan_row.id}:{idx}:{plan_row.plan_hash[:12]}",
                )
            )
        incident.status = "awaiting_approval"
        inv_run.status = "waiting_approval"
    else:
        incident.status = result.get("status", "escalated")
        inv_run.status = "completed"
        inv_run.completed_at = datetime.now(UTC)
        if result.get("final_report"):
            db.add(IncidentReport(incident_id=incident.id, report_content=result["final_report"]))

    inv_run.state_snapshot = {
        "status": incident.status,
        "probable_root_cause": result.get("probable_root_cause"),
        "critic_feedback": result.get("critic_feedback"),
        "tool_calls": result.get("tool_calls", 0),
        "token_usage": result.get("token_usage", 0),
    }
    await db.commit()
    publish_incident_event(
        incident.id,
        "investigation.updated",
        {"status": incident.status, "investigation_id": inv_run.id},
    )
    return {"investigation_id": inv_run.id, "status": incident.status, "thread_id": thread_id}


async def resume_incident_after_approval(incident_id: str, decision: str) -> dict[str, Any]:
    graph = build_investigation_graph(
        deps=InvestigationDeps(rag_pipeline=_build_rag()), checkpointer=_CHECKPOINTER
    )
    return await graph.ainvoke(
        Command(resume={"decision": decision}),
        config={"configurable": {"thread_id": f"thread-{incident_id}"}},
    )
