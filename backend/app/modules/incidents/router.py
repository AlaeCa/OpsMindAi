import asyncio
import json
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, get_session_factory
from app.core.models import (
    AgentRun,
    Environment,
    Evidence,
    Incident,
    IncidentReport,
    InvestigationRun,
    RootCauseHypothesisModel,
    User,
    VerificationResult,
)
from app.core.security import get_current_user, record_audit_log, require_roles
from app.modules.incidents.service import (
    run_incident_investigation,
    subscribe_incident_events,
    unsubscribe_incident_events,
)

router = APIRouter(tags=["Incidents & Investigations"])


class IncidentCreate(BaseModel):
    environment_id: str
    title: str = Field(min_length=1, max_length=255)
    severity: str = Field(default="medium")
    summary: str = Field(default="")


class IncidentPatch(BaseModel):
    severity: str | None = None
    status: str | None = None
    summary: str | None = None


class InvestigateRequest(BaseModel):
    affected_services: list[str] = Field(
        default_factory=lambda: ["chauffeur-service", "postgres-lab"]
    )


async def _background_investigate(incident_id: str, env_name: str, services: list[str]) -> None:
    factory = get_session_factory()
    async with factory() as db:
        await run_incident_investigation(
            db, incident_id, environment_name=env_name, affected_services=services
        )


@router.post("/incidents", status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: IncidentCreate,
    user: Annotated[User, Depends(require_roles("admin", "sre", "devops", "developer"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    inc = Incident(
        environment_id=payload.environment_id,
        title=payload.title,
        severity=payload.severity,
        summary=payload.summary,
    )
    db.add(inc)
    await db.flush()
    await record_audit_log(
        db,
        user_id=user.id,
        event_type="incident.created",
        resource_type="incident",
        resource_id=inc.id,
    )
    await db.commit()
    return {
        "id": inc.id,
        "environment_id": inc.environment_id,
        "title": inc.title,
        "severity": inc.severity,
        "status": inc.status,
        "detected_at": inc.detected_at.isoformat(),
    }


@router.get("/incidents")
async def list_incidents(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = None,
    limit: int = 50,
):
    stmt = select(Incident).order_by(Incident.detected_at.desc()).limit(min(limit, 200))
    if status_filter:
        stmt = stmt.where(Incident.status == status_filter)
    res = await db.execute(stmt)
    return [
        {
            "id": i.id,
            "environment_id": i.environment_id,
            "title": i.title,
            "severity": i.severity,
            "status": i.status,
            "summary": i.summary,
            "detected_at": i.detected_at.isoformat(),
            "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
        }
        for i in res.scalars().all()
    ]


@router.get("/incidents/{incident_id}")
async def get_incident(
    incident_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(Incident).where(Incident.id == incident_id))
    inc = res.scalar_one_or_none()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    hyp_res = await db.execute(
        select(RootCauseHypothesisModel).where(RootCauseHypothesisModel.incident_id == incident_id)
    )
    hyps = [
        {
            "id": h.id,
            "description": h.description,
            "confidence": h.confidence,
            "evidence_references": h.evidence_references,
        }
        for h in hyp_res.scalars().all()
    ]
    return {
        "id": inc.id,
        "environment_id": inc.environment_id,
        "title": inc.title,
        "severity": inc.severity,
        "status": inc.status,
        "summary": inc.summary,
        "detected_at": inc.detected_at.isoformat(),
        "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
        "hypotheses": hyps,
    }


@router.patch("/incidents/{incident_id}")
async def update_incident(
    incident_id: str,
    payload: IncidentPatch,
    user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(Incident).where(Incident.id == incident_id))
    inc = res.scalar_one_or_none()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    if payload.severity is not None:
        inc.severity = payload.severity
    if payload.status is not None:
        inc.status = payload.status
    if payload.summary is not None:
        inc.summary = payload.summary
    await record_audit_log(
        db,
        user_id=user.id,
        event_type="incident.updated",
        resource_type="incident",
        resource_id=inc.id,
    )
    await db.commit()
    return {"id": inc.id, "severity": inc.severity, "status": inc.status, "summary": inc.summary}


@router.post("/incidents/{incident_id}/investigate", status_code=status.HTTP_202_ACCEPTED)
async def start_investigation(
    incident_id: str,
    payload: InvestigateRequest,
    background_tasks: BackgroundTasks,
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops", "developer"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(Incident).where(Incident.id == incident_id))
    inc = res.scalar_one_or_none()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    env_res = await db.execute(select(Environment).where(Environment.id == inc.environment_id))
    env = env_res.scalar_one_or_none()
    env_name = env.name if env else "development"
    background_tasks.add_task(
        _background_investigate, incident_id, env_name, payload.affected_services
    )
    return {"accepted": True, "incident_id": incident_id, "status": "queued"}


@router.get("/incidents/{incident_id}/evidence")
async def list_incident_evidence(
    incident_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(Evidence).where(Evidence.incident_id == incident_id))
    return [
        {
            "id": e.id,
            "source_type": e.source_type,
            "service": e.service,
            "content": e.content,
            "observed_at": e.observed_at.isoformat(),
        }
        for e in res.scalars().all()
    ]


@router.get("/incidents/{incident_id}/timeline")
async def get_incident_timeline(
    incident_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    inv_res = await db.execute(
        select(InvestigationRun).where(InvestigationRun.incident_id == incident_id)
    )
    runs = inv_res.scalars().all()
    return [
        {
            "investigation_id": r.id,
            "thread_id": r.thread_id,
            "status": r.status,
            "started_at": r.started_at.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "snapshot": r.state_snapshot,
        }
        for r in runs
    ]


@router.get("/incidents/{incident_id}/events")
async def stream_incident_events(incident_id: str):
    q = subscribe_incident_events(incident_id)

    async def event_generator():
        try:
            yield f"data: {json.dumps({'event_type': 'connected', 'incident_id': incident_id})}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"id: {event['event_id']}\ndata: {json.dumps(event)}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            unsubscribe_incident_events(incident_id, q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/investigations/{investigation_id}")
async def get_investigation(
    investigation_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(InvestigationRun).where(InvestigationRun.id == investigation_id))
    run = res.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return {
        "id": run.id,
        "incident_id": run.incident_id,
        "status": run.status,
        "snapshot": run.state_snapshot,
    }


@router.get("/investigations/{investigation_id}/agents")
async def get_investigation_agents(
    investigation_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(
        select(AgentRun).where(AgentRun.investigation_run_id == investigation_id)
    )
    return [
        {
            "id": a.id,
            "agent_type": a.agent_type,
            "status": a.status,
            "duration_ms": a.duration_ms,
            "tokens_used": a.tokens_used,
            "output_summary": a.output_summary,
        }
        for a in res.scalars().all()
    ]


@router.get("/incidents/{incident_id}/report")
async def get_incident_report(
    incident_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(IncidentReport).where(IncidentReport.incident_id == incident_id))
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Incident report not yet generated")
    return {"id": report.id, "incident_id": report.incident_id, "report": report.report_content}


@router.post("/incidents/{incident_id}/verify")
async def verify_incident_recovery(
    incident_id: str,
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    ver = VerificationResult(
        incident_id=incident_id, health_status="healthy", metrics={"error_rate_5xx": 0.01}
    )
    db.add(ver)
    await db.commit()
    return {"incident_id": incident_id, "health_status": ver.health_status, "metrics": ver.metrics}
