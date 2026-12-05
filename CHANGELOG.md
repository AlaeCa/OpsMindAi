# Changelog

All notable changes to **OpsMind AI** will be documented in this file.

## [0.1.0] - 2026-12-05

### Added
- **Phase 0:** `AGENTS.md`, `IMPLEMENTATION_PLAN.md`, `TASKS.md`, `PROGRESS.md`, `docs/architecture.md`, ADRs, `.env.example`, `README.md`.
- **Phase 1:** Multi-profile `docker-compose.yml`, Prometheus/Alertmanager/Loki/Alloy/Tempo/Grafana/Nginx configs, 3 instrumented simulation lab services, and 12 reproducible scenarios (`SC01`–`SC12`).
- **Phase 2:** FastAPI backend core, secret redaction, prompt-injection detection, provider-independent LLM factory, typed tool adapters, and basic telemetry agents.
- **Phase 3 & 4:** LangGraph `StateGraph` orchestration with parallel fan-out/fan-in, bounded critic loop, HITL `interrupt()`, Hybrid RAG (`Qdrant` + BM25 + RRF), and `knowledge-base/` runbooks.
- **Phase 5 & 6:** 22-table SQLAlchemy async schema, Alembic migrations, JWT + RBAC, Alertmanager deduplication, SSE live events, Celery workers, deterministic policy engine, and isolated `remediation-executor/`.
- **Phase 7:** React + TypeScript + Tailwind + React Flow + Recharts dashboard with 11 pages.
- **Phase 8:** 50-case evaluation dataset & benchmark runner, GitHub Actions CI workflow, and complete technical documentation.
