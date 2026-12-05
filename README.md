# OpsMind AI — Multi-Agent AIOps & Incident Response Platform

**OpsMind AI** is a stateful multi-agent AIOps and incident response platform built with **FastAPI**, **LangGraph**, **LangChain**, **Qdrant**, **PostgreSQL**, **Redis**, **Prometheus**, **Loki**, **Grafana**, and **React + TypeScript**.

## Key Capabilities

- **Alert Ingestion & Deduplication:** Accepts Alertmanager webhooks, deduplicates by fingerprint/environment, classifies severity, and triggers async investigations.
- **11-Agent LangGraph Orchestration:** Supervisor-led parallel investigation (`Log`, `Metrics`, `Infrastructure`, `Dependency`, `Knowledge` agents), `Root Cause` correlation, `Critic` verification, `Remediation` planning, `Verification`, and `Reporting`.
- **Agentic Hybrid RAG:** Operational runbooks and verified postmortems indexed in Qdrant with dense + sparse (BM25) search, Reciprocal Rank Fusion (RRF), reranking, and prompt-injection isolation.
- **Controlled Remediation & Guardrails:** Deterministic policy engine, plan-hash-bound human-in-the-loop approvals, resource locks, and an isolated `remediation-executor` with typed action allowlists (no Docker socket in the AI backend).
- **Simulation Laboratory:** Isolated multi-service lab with 12 reproducible failure scenarios (`SC01`–`SC12`).
- **Evaluation Framework:** 50+ labelled incident scenarios comparing single-agent, sequential, parallel supervisor, and supervisor + RAG + critic architectures.

## Repository Structure

```text
├── backend/                  # FastAPI modular monolith, LangGraph agents, RAG, Celery workers
├── remediation-executor/     # Isolated restricted infrastructure executor service
├── frontend/                 # React + TypeScript + Tailwind + React Flow + Recharts dashboard
├── infrastructure/           # Prometheus, Alertmanager, Loki, Alloy, Tempo, Grafana, Nginx
├── simulation-lab/           # Instrumented demo services & 12 incident simulation scenarios
├── knowledge-base/           # Operational runbooks, technical docs, historical incidents
├── datasets/evaluation/      # 50+ labelled multi-agent evaluation cases
├── docs/                     # Architecture, ADRs, API, Security, Evaluation, Deployment docs
└── docker-compose.yml        # Multi-profile deployment (core, observability, simulation, tracing)
```

## Quick Start

1. Copy `.env.example` to `.env` and adjust settings if needed.
2. Start core + observability + simulation stacks:
   ```bash
   docker compose --profile core --profile observability --profile simulation up -d --build
   ```
3. Run backend tests locally:
   ```bash
   cd backend && uv sync --all-extras && uv run pytest
   ```
4. Run frontend locally:
   ```bash
   cd frontend && npm ci && npm run dev
   ```

See [docs/architecture.md](docs/architecture.md) and [OpsMind_AI_CDC.md](OpsMind_AI_CDC.md) for full specifications.
