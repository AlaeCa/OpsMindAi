# ADR-001: Modular Monolith with Isolated Remediation Executor

- **Status:** Accepted
- **Date:** 2026-12-05

## Context
OpsMind AI coordinates 11 specialised AI agents, observability adapters, RAG retrieval, incident persistence, and infrastructure remediation. Splitting every agent into its own microservice would introduce unnecessary network latency, distributed state complexity, and operational overhead. Conversely, giving the AI backend direct Docker socket access creates a critical security risk.

## Decision
1. Implement the backend as a **modular monolith** (`backend/app/modules/*`, `backend/app/agents/*`, `backend/app/orchestration/*`) with clean internal boundaries.
2. Run long-lived LangGraph investigations asynchronously via **Celery workers** backed by Redis.
3. Isolate all state-changing infrastructure actions into a separate **`remediation-executor`** service with strict action/target allowlists, service-token authentication, and zero LLM involvement.

## Consequences
- Simple local development, testing, and debugging.
- Strong security boundary between untrusted LLM reasoning and infrastructure control.
