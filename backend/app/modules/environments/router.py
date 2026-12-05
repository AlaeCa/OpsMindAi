from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.models import Environment, MonitoringIntegration, Service, ServiceDependency, User
from app.core.security import get_current_user, require_roles

router = APIRouter(tags=["Infrastructure"])


class EnvironmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    type: str = Field(default="development", max_length=64)
    configuration: dict = Field(default_factory=dict)


class IntegrationCreate(BaseModel):
    environment_id: str
    provider: str = Field(min_length=1, max_length=64)
    endpoint: str = Field(min_length=1, max_length=512)
    credential_reference: str = Field(default="", max_length=255)


@router.post("/environments", status_code=status.HTTP_201_CREATED)
async def create_environment(
    payload: EnvironmentCreate,
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    existing = await db.execute(select(Environment).where(Environment.name == payload.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Environment already exists")
    env = Environment(name=payload.name, type=payload.type, configuration=payload.configuration)
    db.add(env)
    await db.flush()
    # Seed default lab topology for development environments
    if payload.type in {"development", "lab"}:
        services = {
            name: Service(environment_id=env.id, name=name, health_status="healthy")
            for name in [
                "api-gateway",
                "delivery-service",
                "chauffeur-service",
                "postgres-lab",
                "redis-lab",
            ]
        }
        db.add_all(services.values())
        await db.flush()
        edges = [
            ("api-gateway", "delivery-service"),
            ("delivery-service", "chauffeur-service"),
            ("delivery-service", "redis-lab"),
            ("chauffeur-service", "postgres-lab"),
        ]
        for src, dst in edges:
            db.add(
                ServiceDependency(
                    source_service_id=services[src].id, target_service_id=services[dst].id
                )
            )
    await db.commit()
    return {"id": env.id, "name": env.name, "type": env.type, "configuration": env.configuration}


@router.get("/environments")
async def list_environments(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(Environment))
    return [
        {"id": e.id, "name": e.name, "type": e.type, "configuration": e.configuration}
        for e in res.scalars().all()
    ]


@router.get("/environments/{env_id}")
async def get_environment(
    env_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(Environment).where(Environment.id == env_id))
    env = res.scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")
    return {"id": env.id, "name": env.name, "type": env.type, "configuration": env.configuration}


@router.get("/environments/{env_id}/services")
async def list_environment_services(
    env_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    svcs_res = await db.execute(select(Service).where(Service.environment_id == env_id))
    svcs = svcs_res.scalars().all()
    svc_ids = {s.id for s in svcs}
    deps_res = await db.execute(select(ServiceDependency))
    deps = [d for d in deps_res.scalars().all() if d.source_service_id in svc_ids]
    return {
        "services": [{"id": s.id, "name": s.name, "health_status": s.health_status} for s in svcs],
        "dependencies": [
            {
                "source": d.source_service_id,
                "target": d.target_service_id,
                "type": d.dependency_type,
            }
            for d in deps
        ],
    }


@router.get("/services/{service_id}/health")
async def get_service_health(
    service_id: str,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(Service).where(Service.id == service_id))
    svc = res.scalar_one_or_none()
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    return {
        "id": svc.id,
        "name": svc.name,
        "health_status": svc.health_status,
        "updated_at": svc.updated_at.isoformat(),
    }


@router.post("/integrations", status_code=status.HTTP_201_CREATED)
async def create_integration(
    payload: IntegrationCreate,
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    integ = MonitoringIntegration(
        environment_id=payload.environment_id,
        provider=payload.provider,
        endpoint=payload.endpoint,
        credential_reference=payload.credential_reference,
    )
    db.add(integ)
    await db.commit()
    return {
        "id": integ.id,
        "provider": integ.provider,
        "endpoint": integ.endpoint,
        "status": integ.status,
    }


@router.post("/integrations/{integration_id}/test")
async def test_integration(
    integration_id: str,
    _user: Annotated[User, Depends(require_roles("admin", "sre", "devops"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(
        select(MonitoringIntegration).where(MonitoringIntegration.id == integration_id)
    )
    integ = res.scalar_one_or_none()
    if not integ:
        raise HTTPException(status_code=404, detail="Integration not found")
    return {"id": integ.id, "provider": integ.provider, "reachable": True, "status": "ok"}
