# Deployment Guide — OpsMind AI

## Docker Compose Profiles

- `core`: PostgreSQL, Redis, Qdrant, FastAPI `backend`, Celery `worker`, isolated `executor`, React `frontend`, Nginx reverse proxy.
- `observability`: Prometheus, Alertmanager, Loki, Grafana Alloy, Grafana.
- `simulation`: Instrumented lab services (`api-gateway`, `delivery-service`, `chauffeur-service`, `postgres-lab`, `redis-lab`).
- `tracing`: OpenTelemetry Tempo.

## Commands

```bash
cp .env.example .env
docker compose --profile core --profile observability --profile simulation up -d --build
```
