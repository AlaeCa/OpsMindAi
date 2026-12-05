import os
from fastapi.testclient import TestClient

from app.main import _EXECUTED_KEYS, app

client = TestClient(app)
HEADERS = {"X-Service-Token": "dev-executor-token-change-me"}


def test_executor_disabled_by_default(monkeypatch):
    monkeypatch.setenv("REMEDIATION_ENABLED", "false")
    resp = client.post(
        "/execute",
        headers=HEADERS,
        json={
            "action_type": "restart_service",
            "target_service": "chauffeur-service",
            "environment": "development",
            "idempotency_key": "key-0001",
            "plan_hash": "hash12345678",
        },
    )
    assert resp.status_code == 403


def test_executor_blocks_prohibited_target_and_shell(monkeypatch):
    monkeypatch.setenv("REMEDIATION_ENABLED", "true")
    resp = client.post(
        "/execute",
        headers=HEADERS,
        json={
            "action_type": "restart_service",
            "target_service": "prod-db",
            "environment": "development",
            "idempotency_key": "key-0002",
            "plan_hash": "hash12345678",
        },
    )
    assert resp.status_code == 403

    resp2 = client.post(
        "/execute",
        headers=HEADERS,
        json={
            "action_type": "rm -rf /",
            "target_service": "chauffeur-service",
            "environment": "development",
            "idempotency_key": "key-0003",
            "plan_hash": "hash12345678",
        },
    )
    assert resp2.status_code == 403


def test_executor_idempotency(monkeypatch):
    _EXECUTED_KEYS.clear()
    monkeypatch.setenv("REMEDIATION_ENABLED", "true")
    payload = {
        "action_type": "restart_service",
        "target_service": "chauffeur-service",
        "environment": "development",
        "idempotency_key": "key-idem-1",
        "plan_hash": "hash12345678",
    }
    r1 = client.post("/execute", headers=HEADERS, json=payload)
    assert r1.status_code == 200
    assert r1.json().get("idempotent_replay") is None

    r2 = client.post("/execute", headers=HEADERS, json=payload)
    assert r2.status_code == 200
    assert r2.json().get("idempotent_replay") is True
