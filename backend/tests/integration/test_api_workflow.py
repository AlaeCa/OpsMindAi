import pytest
from httpx import ASGITransport, AsyncClient

from app.core.database import init_db
from app.main import app


@pytest.mark.asyncio
async def test_end_to_end_api_auth_alerts_knowledge_and_stats():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health
        h = await client.get("/health")
        assert h.status_code == 200

        # 2. Register SRE user
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "sre@example.com",
                "password": "StrongPassword123!",
                "full_name": "SRE Lead",
                "role": "sre",
            },
        )
        assert reg.status_code in (201, 409)
        if reg.status_code == 201:
            token = reg.json()["access_token"]
        else:
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": "sre@example.com", "password": "StrongPassword123!"},
            )
            token = login.json()["access_token"]

        headers = {"Authorization": f"Bearer {token}"}

        # 3. Alertmanager webhook + deduplication
        webhook_payload = {
            "alerts": [
                {
                    "status": "firing",
                    "labels": {
                        "alertname": "ServiceDown",
                        "severity": "critical",
                        "environment": "development",
                        "service": "chauffeur-service",
                    },
                    "annotations": {"summary": "chauffeur-service is down"},
                    "fingerprint": "fp-test-001",
                }
            ]
        }
        w1 = await client.post(
            "/api/v1/webhooks/alertmanager",
            headers={"Authorization": "Bearer dev-webhook-secret-change-me"},
            json=webhook_payload,
        )
        assert w1.status_code == 202
        assert len(w1.json()["created_incident_ids"]) == 1

        w2 = await client.post(
            "/api/v1/webhooks/alertmanager",
            headers={"Authorization": "Bearer dev-webhook-secret-change-me"},
            json=webhook_payload,
        )
        assert w2.status_code == 202
        assert w2.json()["deduplicated"] == 1

        # 4. Knowledge search
        ks = await client.post(
            "/api/v1/knowledge/search",
            headers=headers,
            json={"query": "PostgreSQL connection refused"},
        )
        assert ks.status_code == 200
        assert len(ks.json()) >= 1

        # 5. Statistics
        st = await client.get("/api/v1/statistics", headers=headers)
        assert st.status_code == 200
        assert st.json()["total_incidents"] >= 1
