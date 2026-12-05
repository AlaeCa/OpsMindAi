import hashlib
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.models import Alert, Environment, Incident, User
from app.core.security import get_current_user

router = APIRouter(tags=["Alerts"])


class AlertmanagerItem(BaseModel):
    status: str = "firing"
    labels: dict[str, str] = Field(default_factory=dict)
    annotations: dict[str, str] = Field(default_factory=dict)
    fingerprint: str | None = None


class AlertmanagerWebhookPayload(BaseModel):
    receiver: str = "opsmind-webhook"
    status: str = "firing"
    alerts: list[AlertmanagerItem] = Field(default_factory=list)


def _compute_fingerprint(item: AlertmanagerItem) -> str:
    if item.fingerprint:
        return item.fingerprint
    raw = "|".join(f"{k}={v}" for k, v in sorted(item.labels.items()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


@router.post("/webhooks/alertmanager", status_code=status.HTTP_202_ACCEPTED)
async def receive_alertmanager_webhook(
    payload: AlertmanagerWebhookPayload,
    db: Annotated[AsyncSession, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
):
    settings = get_settings()
    if settings.alertmanager_webhook_secret:
        expected = f"Bearer {settings.alertmanager_webhook_secret}"
        if authorization != expected:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook secret"
            )

    created_incidents: list[str] = []
    deduplicated = 0

    for item in payload.alerts:
        env_name = item.labels.get("environment", "development")
        env_res = await db.execute(select(Environment).where(Environment.name == env_name))
        env = env_res.scalar_one_or_none()
        if not env:
            env = Environment(name=env_name, type=env_name)
            db.add(env)
            await db.flush()

        fp = _compute_fingerprint(item)
        existing_alert = await db.execute(
            select(Alert).where(
                Alert.environment_id == env.id,
                Alert.fingerprint == fp,
                Alert.status == item.status,
            )
        )
        if existing_alert.scalar_one_or_none():
            deduplicated += 1
            continue

        severity = item.labels.get("severity", "medium").lower()
        alert_name = item.labels.get("alertname", "InfrastructureAlert")
        summary = (
            item.annotations.get("summary") or item.annotations.get("description") or alert_name
        )

        incident_id: str | None = None
        if item.status == "firing":
            inc = Incident(
                environment_id=env.id,
                title=f"[{severity.upper()}] {summary}",
                severity=severity,
                status="detected",
                summary=summary,
            )
            db.add(inc)
            await db.flush()
            incident_id = inc.id
            created_incidents.append(inc.id)

        db.add(
            Alert(
                incident_id=incident_id,
                environment_id=env.id,
                fingerprint=fp,
                alert_name=alert_name,
                severity=severity,
                status=item.status,
                labels=item.labels,
                annotations=item.annotations,
            )
        )

    await db.commit()
    return {
        "accepted": True,
        "processed": len(payload.alerts),
        "deduplicated": deduplicated,
        "created_incident_ids": created_incidents,
    }


@router.get("/alerts")
async def list_alerts(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 50,
) -> list[dict[str, Any]]:
    res = await db.execute(select(Alert).order_by(Alert.received_at.desc()).limit(min(limit, 200)))
    return [
        {
            "id": a.id,
            "incident_id": a.incident_id,
            "environment_id": a.environment_id,
            "fingerprint": a.fingerprint,
            "alert_name": a.alert_name,
            "severity": a.severity,
            "status": a.status,
            "labels": a.labels,
            "received_at": a.received_at.isoformat(),
        }
        for a in res.scalars().all()
    ]
