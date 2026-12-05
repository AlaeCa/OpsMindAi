from datetime import UTC, datetime, timedelta
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.models import (
    Approval,
    ExecutionResult,
    Incident,
    RemediationActionModel,
    RemediationPlanModel,
    User,
)
from app.core.security import get_current_user, record_audit_log, require_roles
from app.policies.approval_policy import validate_approval_record

router = APIRouter(tags=["Remediation & Approvals"])

# In-process resource-level execution lock (backed by Redis in multi-worker prod)
_ACTIVE_RESOURCE_LOCKS: set[str] = set()


class ApprovalDecisionRequest(BaseModel):
    plan_hash: str
    plan_version: int = 1
    reason: str = ""


@router.get("/incidents/{incident_id}/remediation-plans")
async def list_incident_plans(
    incident_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(
        select(RemediationPlanModel).where(RemediationPlanModel.incident_id == incident_id)
    )
    return [
        {
            "id": p.id,
            "incident_id": p.incident_id,
            "version": p.version,
            "risk_level": p.risk_level,
            "plan_hash": p.plan_hash,
            "status": p.status,
            "plan_payload": p.plan_payload,
            "created_at": p.created_at.isoformat(),
        }
        for p in res.scalars().all()
    ]


@router.get("/remediation-plans")
async def list_all_plans(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(
        select(RemediationPlanModel).order_by(RemediationPlanModel.created_at.desc())
    )
    return [
        {
            "id": p.id,
            "incident_id": p.incident_id,
            "version": p.version,
            "risk_level": p.risk_level,
            "plan_hash": p.plan_hash,
            "status": p.status,
            "plan_payload": p.plan_payload,
            "created_at": p.created_at.isoformat(),
        }
        for p in res.scalars().all()
    ]


@router.get("/remediation-plans/{plan_id}")
async def get_plan(
    plan_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(RemediationPlanModel).where(RemediationPlanModel.id == plan_id))
    plan = res.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="Remediation plan not found")
    return {
        "id": plan.id,
        "incident_id": plan.incident_id,
        "version": plan.version,
        "risk_level": plan.risk_level,
        "plan_hash": plan.plan_hash,
        "status": plan.status,
        "plan_payload": plan.plan_payload,
    }


@router.post("/remediation-plans/{plan_id}/approve")
async def approve_plan(
    plan_id: str,
    payload: ApprovalDecisionRequest,
    user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(RemediationPlanModel).where(RemediationPlanModel.id == plan_id))
    plan = res.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="Remediation plan not found")
    if payload.plan_version != plan.version or payload.plan_hash != plan.plan_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Plan version or hash mismatch"
        )

    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.approval_expiry_minutes)
    approval = Approval(
        plan_id=plan.id,
        user_id=user.id,
        decision="approved",
        plan_version=plan.version,
        plan_hash=plan.plan_hash,
        reason=payload.reason,
        expires_at=expires_at,
    )
    plan.status = "approved"
    db.add(approval)
    await record_audit_log(
        db,
        user_id=user.id,
        event_type="remediation.approved",
        resource_type="remediation_plan",
        resource_id=plan.id,
        details={"plan_hash": plan.plan_hash, "version": plan.version},
    )
    await db.commit()
    return {"status": "approved", "plan_id": plan.id, "expires_at": expires_at.isoformat()}


@router.post("/remediation-plans/{plan_id}/reject")
async def reject_plan(
    plan_id: str,
    payload: ApprovalDecisionRequest,
    user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(RemediationPlanModel).where(RemediationPlanModel.id == plan_id))
    plan = res.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="Remediation plan not found")
    plan.status = "rejected"
    db.add(
        Approval(
            plan_id=plan.id,
            user_id=user.id,
            decision="rejected",
            plan_version=plan.version,
            plan_hash=plan.plan_hash,
            reason=payload.reason,
            expires_at=datetime.now(UTC),
        )
    )
    await record_audit_log(
        db,
        user_id=user.id,
        event_type="remediation.rejected",
        resource_type="remediation_plan",
        resource_id=plan.id,
    )
    await db.commit()
    return {"status": "rejected", "plan_id": plan.id}


@router.post("/remediation-plans/{plan_id}/execute")
async def execute_plan(
    plan_id: str,
    user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    settings = get_settings()
    if not settings.remediation_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Remediation execution is disabled by configuration",
        )

    plan_res = await db.execute(
        select(RemediationPlanModel).where(RemediationPlanModel.id == plan_id)
    )
    plan = plan_res.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="Remediation plan not found")
    if plan.status == "executed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Plan already executed (idempotency guard)"
        )

    app_res = await db.execute(
        select(Approval).where(Approval.plan_id == plan.id).order_by(Approval.created_at.desc())
    )
    approval = app_res.scalar_one_or_none()
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Human approval required before execution"
        )

    valid, msg = validate_approval_record(
        decision=approval.decision,
        approved_plan_hash=approval.plan_hash,
        current_plan_hash=plan.plan_hash,
        approved_version=approval.plan_version,
        current_version=plan.version,
        expires_at=approval.expires_at,
    )
    if not valid:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)

    act_res = await db.execute(
        select(RemediationActionModel).where(RemediationActionModel.plan_id == plan.id)
    )
    actions = act_res.scalars().all()

    results = []
    for act in actions:
        lock_key = f"exec:{act.target}"
        if lock_key in _ACTIVE_RESOURCE_LOCKS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Resource lock active for {act.target}",
            )
        _ACTIVE_RESOURCE_LOCKS.add(lock_key)
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{settings.remediation_executor_url.rstrip('/')}/execute",
                    headers={"X-Service-Token": settings.executor_service_token},
                    json={
                        "action_type": act.action_type,
                        "target_service": act.target,
                        "environment": "development",
                        "idempotency_key": act.idempotency_key,
                        "plan_hash": plan.plan_hash,
                    },
                )
                resp.raise_for_status()
                exec_out = resp.json()
            db.add(ExecutionResult(action_id=act.id, status="success", output=exec_out))
            results.append(exec_out)
        finally:
            _ACTIVE_RESOURCE_LOCKS.discard(lock_key)

    plan.status = "executed"
    inc_res = await db.execute(select(Incident).where(Incident.id == plan.incident_id))
    inc = inc_res.scalar_one_or_none()
    if inc:
        inc.status = "verifying"

    await record_audit_log(
        db,
        user_id=user.id,
        event_type="remediation.executed",
        resource_type="remediation_plan",
        resource_id=plan.id,
        details={"results_count": len(results)},
    )
    await db.commit()
    return {"status": "executed", "plan_id": plan.id, "results": results}
