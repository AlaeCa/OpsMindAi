# IMPLEMENTATION_PLAN.md — OpsMind AI

## 1. Overview

This plan translates `OpsMind_AI_CDC.md` into an incremental, verifiable engineering roadmap for **OpsMind AI — Multi-Agent AIOps & Incident Response Platform**.

### Architectural Assumptions
1. **Python 3.12+ / 3.14 compatibility:** Pin compatible versions of FastAPI, Pydantic v2, SQLAlchemy 2.x (async), LangGraph, LangChain, Qdrant Client, and Celery in `backend/pyproject.toml` and verify via `uv sync` and `pytest`.
2. **Provider-independent LLM layer:** Support `mock` (deterministic test provider for CI/unit tests), `ollama`, `openai`, `gemini`, and `groq` via a unified factory interface (`app/providers/llm_factory.py`) so all core workflows run deterministically without paid API keys.
3. **Simulation Lab:** Provide self-contained instrumented FastAPI/Python demonstration services (`api-gateway`, `delivery-service`, `chauffeur-service`, `postgres-lab`, `redis-lab`) in `simulation-lab/` with Prometheus `/metrics`, OpenTelemetry/structured JSON logs, and `/health` endpoints, plus optional integration hooks for CoopLogistics.
4. **Restricted Infrastructure & Remediation Boundary:** The backend/worker communicates with a dedicated `remediation-executor` HTTP service over a private Docker network using a shared service token. The `backend` never mounts `/var/run/docker.sock`.
5. **RAG & Embeddings:** Support both HuggingFace/sentence-transformers embeddings and a lightweight deterministic local hash/TF-IDF fallback embedder in test/offline environments so RAG tests run reliably without network downloads.

## 2. Implementation Phases

### Phase 0 — Project Analysis & Foundation
- Read `OpsMind_AI_CDC.md` completely.
- Create `AGENTS.md`, `IMPLEMENTATION_PLAN.md`, `TASKS.md`, `PROGRESS.md`, `CHANGELOG.md`, `README.md`, `docs/architecture.md`, `docs/adr/`.
- Create initial repository structure matching CDC Section 19.

### Phase 1 — DevOps Laboratory
- Configure root `docker-compose.yml` with profiles (`core`, `observability`, `simulation`, `tracing`).
- Configure Prometheus (`alert-rules.yml`), Alertmanager (webhook to backend), Loki, Grafana Alloy, Tempo, Grafana dashboards, Nginx reverse proxy.
- Build `simulation-lab/` services (`api-gateway`, `delivery-service`, `chauffeur-service`) and 12 reproducible incident scenario scripts (`SC01`–`SC12`).

### Phase 2 — Basic Agents & Tool Adapters
- Initialize `backend/` with `pyproject.toml`, `uv`, FastAPI, Pydantic settings, structured logging, secret redaction.
- Implement LLM provider abstraction (`llm_factory.py`) with deterministic `mock` provider + live providers.
- Implement typed, bounded, timeout-enforced tool adapters: Prometheus, Loki, Infrastructure inspection, Tempo/Traces, Service dependencies.
- Implement `LogAnalysisAgent`, `MetricsAnalysisAgent`, `InfrastructureAgent`, `DependencyAgent` with structured Pydantic outputs and unit tests.

### Phase 3 — Multi-Agent Orchestration (LangGraph)
- Implement `IncidentState` TypedDict with reducers (`operator.add`), deduplicated evidence store, and atomic budget tracking.
- Implement `SupervisorAgent`, parallel fan-out/fan-in investigation, `RootCauseAgent`, conditional routing, bounded reinvestigation, and escalation on budget exhaustion.
- Implement persistent LangGraph checkpointing (SQLite/PostgreSQL checkpointer interface) and execution budgets (`MAX_INVESTIGATION_ROUNDS=3`, `MAX_AGENT_CALLS=20`, `MAX_TOOL_CALLS=30`).

### Phase 4 — Agentic RAG
- Create operational runbooks and reviewed historical incident records in `knowledge-base/`.
- Implement document ingestion (Markdown/PDF/text), chunking, metadata extraction, deduplication.
- Configure Qdrant vector store + sparse BM25/keyword hybrid retrieval + Reciprocal Rank Fusion (RRF) + reranking + prompt-injection sanitization.
- Implement `KnowledgeAgent` and `CriticAgent`.

### Phase 5 — Backend Persistence, Auth & REST APIs
- Implement SQLAlchemy 2.0 async models and Alembic migrations for all 22 CDC tables.
- Implement JWT authentication, RBAC (`admin`, `sre`, `devops`, `developer`, `viewer`), environment isolation, rate limiting, and audit logging.
- Implement Alertmanager webhook ingestion (deduplication, severity classification, auto-incident creation), Incident management API, Celery/Redis background workers, and SSE live event streaming.

### Phase 6 — Controlled Remediation & Verification
- Implement `RemediationAgent` (proposes structured `RemediationPlan` with `plan_hash` and `version`).
- Implement deterministic policy engine (`action_policy`, `risk_policy`, `approval_policy`).
- Implement human approval workflow (expiry, version/hash binding, idempotency, resource locks).
- Implement isolated `remediation-executor/` service with typed allowlists and revalidation.
- Implement `VerificationAgent` and `ReportingAgent` (post-incident report generation).

### Phase 7 — Frontend Dashboard
- Initialize React + TypeScript + Vite + Tailwind CSS + shadcn/ui-style components.
- Implement all 11+ pages: Login, Overview, Incidents, Incident Details (timeline, evidence, hypotheses, approvals, verification), Agent Execution (React Flow), Infrastructure & Dependencies (React Flow), Approvals, Knowledge Base, Evaluation, Settings, Audit Logs.
- Connect to backend REST APIs + SSE live stream via TanStack Query & Zustand.

### Phase 8 — Evaluation, Security Hardening & Delivery
- Create 50+ labelled evaluation cases in `datasets/evaluation/`.
- Implement comparative evaluation pipeline (single-agent, sequential, parallel supervisor, supervisor + RAG + critic).
- Implement comprehensive security, recovery, and end-to-end tests.
- Configure GitHub Actions CI/CD workflow.
- Complete documentation (`docs/agent-design.md`, `docs/database-design.md`, `docs/api.md`, `docs/security.md`, `docs/deployment.md`, `docs/evaluation.md`, `docs/troubleshooting.md`, `docs/traceability-matrix.md`).
