import os
from enum import StrEnum

import httpx
from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field


class AllowedAction(StrEnum):
    START_SERVICE = "start_service"
    RESTART_SERVICE = "restart_service"


class ExecuteRequest(BaseModel):
    action_type: str
    target_service: str = Field(min_length=1, max_length=128)
    environment: str = Field(default="development")
    idempotency_key: str = Field(min_length=4, max_length=128)
    plan_hash: str = Field(min_length=8, max_length=128)


app = FastAPI(title="OpsMind Restricted Remediation Executor", version="0.1.0")

# In-memory idempotency ledger
_EXECUTED_KEYS: dict[str, dict] = {}

LAB_HEALTH_URLS = {
    "api-gateway": "http://api-gateway:8080",
    "delivery-service": "http://delivery-service:8081",
    "chauffeur-service": "http://chauffeur-service:8082",
}


def _get_allowed_services() -> set[str]:
    raw = os.getenv("ALLOWED_SERVICES", "api-gateway,delivery-service,chauffeur-service,postgres-lab,redis-lab")
    return {s.strip() for s in raw.split(",") if s.strip()}


def _get_allowed_envs() -> set[str]:
    raw = os.getenv("ALLOWED_ENVIRONMENTS", "development,lab")
    return {e.strip() for e in raw.split(",") if e.strip()}


def _verify_token(token: str | None) -> None:
    expected = os.getenv("EXECUTOR_SERVICE_TOKEN", "dev-executor-token-change-me")
    if not token or token != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid service token")


@app.get("/health")
def health():
    return {"status": "ok", "remediation_enabled": os.getenv("REMEDIATION_ENABLED", "false").lower() == "true"}


@app.get("/services/{service}/status")
async def get_service_status(
    service: str,
    environment: str = "development",
    x_service_token: str | None = Header(default=None),
):
    _verify_token(x_service_token)
    if service not in _get_allowed_services():
        raise HTTPException(status_code=403, detail=f"Service '{service}' is not allowlisted")

    url = LAB_HEALTH_URLS.get(service)
    if not url:
        return {"service": service, "environment": environment, "status": "unknown"}

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{url}/health")
            return {"service": service, "environment": environment, "status": "running" if resp.status_code == 200 else "unhealthy"}
    except httpx.HTTPError:
        return {"service": service, "environment": environment, "status": "stopped"}


@app.post("/execute")
async def execute_action(
    payload: ExecuteRequest,
    x_service_token: str | None = Header(default=None),
):
    _verify_token(x_service_token)

    if os.getenv("REMEDIATION_ENABLED", "false").lower() != "true":
        raise HTTPException(status_code=403, detail="Remediation executor is disabled by default")
    if payload.environment not in _get_allowed_envs():
        raise HTTPException(status_code=403, detail=f"Environment '{payload.environment}' is prohibited")
    if payload.target_service not in _get_allowed_services():
        raise HTTPException(status_code=403, detail=f"Target '{payload.target_service}' is not allowlisted")
    if payload.action_type not in {AllowedAction.START_SERVICE, AllowedAction.RESTART_SERVICE}:
        raise HTTPException(status_code=403, detail=f"Action '{payload.action_type}' is prohibited")

    if payload.idempotency_key in _EXECUTED_KEYS:
        return {**_EXECUTED_KEYS[payload.idempotency_key], "idempotent_replay": True}

    # In the lab, reset injected faults on HTTP lab services if reachable
    if payload.target_service in LAB_HEALTH_URLS:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(f"{LAB_HEALTH_URLS[payload.target_service]}/admin/fault", json={"reset": True})
        except httpx.HTTPError:
            pass

    result = {
        "status": "executed",
        "action_type": payload.action_type,
        "target_service": payload.target_service,
        "environment": payload.environment,
        "plan_hash": payload.plan_hash,
        "idempotency_key": payload.idempotency_key,
    }
    _EXECUTED_KEYS[payload.idempotency_key] = result
    return result
