from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.models import EvaluationRun, Incident, RemediationPlanModel, Service, User
from app.core.security import get_current_user, require_roles

router = APIRouter(tags=["Statistics & Evaluation"])


class EvaluationLaunchRequest(BaseModel):
    dataset_id: str = "opsmind-eval-50"
    architecture: str = "supervisor_rag_critic"


@router.get("/statistics")
async def get_statistics(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    total_inc = (await db.execute(select(func.count(Incident.id)))).scalar() or 0
    open_inc = (
        await db.execute(
            select(func.count(Incident.id)).where(Incident.status.notin_(["resolved", "closed"]))
        )
    ).scalar() or 0
    pending_plans = (
        await db.execute(
            select(func.count(RemediationPlanModel.id)).where(
                RemediationPlanModel.status == "pending_approval"
            )
        )
    ).scalar() or 0
    healthy_svcs = (
        await db.execute(select(func.count(Service.id)).where(Service.health_status == "healthy"))
    ).scalar() or 0
    return {
        "total_incidents": total_inc,
        "open_incidents": open_inc,
        "pending_approvals": pending_plans,
        "healthy_services": healthy_svcs,
    }


@router.post("/evaluations")
async def launch_evaluation(
    payload: EvaluationLaunchRequest,
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    from app.evaluation.runner import run_benchmark_suite

    metrics = await run_benchmark_suite(architecture=payload.architecture)
    run = EvaluationRun(
        dataset_id=payload.dataset_id,
        architecture=payload.architecture,
        metrics=metrics,
        configuration={"provider": "mock", "architecture": payload.architecture},
    )
    db.add(run)
    await db.commit()
    return {
        "id": run.id,
        "dataset_id": run.dataset_id,
        "architecture": run.architecture,
        "metrics": run.metrics,
    }


@router.get("/evaluations")
async def list_evaluations(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(EvaluationRun).order_by(EvaluationRun.created_at.desc()))
    return [
        {
            "id": e.id,
            "dataset_id": e.dataset_id,
            "architecture": e.architecture,
            "metrics": e.metrics,
            "created_at": e.created_at.isoformat(),
        }
        for e in res.scalars().all()
    ]


@router.get("/evaluations/{eval_id}")
async def get_evaluation(
    eval_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(EvaluationRun).where(EvaluationRun.id == eval_id))
    run = res.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    return {
        "id": run.id,
        "dataset_id": run.dataset_id,
        "architecture": run.architecture,
        "metrics": run.metrics,
    }
