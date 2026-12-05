# Architecture — OpsMind AI

## 1. System Overview

OpsMind AI is a **modular monolith** with asynchronous investigation workers and an isolated, restricted remediation executor. It complements existing observability stacks (Prometheus, Alertmanager, Loki, Grafana Alloy, OpenTelemetry/Tempo) with stateful LangGraph multi-agent investigation, hybrid RAG, deterministic policy guardrails, human-in-the-loop approvals, and post-remediation recovery verification.

```mermaid
flowchart TD
    subgraph LAB["Simulation Lab / Monitored Infrastructure"]
        GW["API Gateway (:8080)"] --> DS["Delivery Service (:8081)"]
        DS --> CS["Chauffeur Service (:8082)"]
        CS --> PG_LAB[("Lab PostgreSQL")]
        DS --> RD_LAB[("Lab Redis")]
    end

    LAB -->|Scrape /metrics| PROM["Prometheus (:9090)"]
    LAB -->|Logs via Alloy| LOKI["Loki (:3100)"]
    LAB -->|OTLP Traces| TEMPO["Tempo (:3200)"]
    PROM --> AM["Alertmanager (:9093)"]
    AM -->|Webhook| API["FastAPI Backend (:8000)"]

    UI["React Dashboard (:80)"] <-->|REST + SSE| API
    API --> REDIS[("Redis Broker & Locks (:6379)")]
    REDIS --> WORKER["Celery Investigation Worker"]
    WORKER --> LG["LangGraph Multi-Agent Engine"]

    LG --> TOOLS["Read-Only Typed Tool Adapters"]
    TOOLS --> PROM
    TOOLS --> LOKI
    TOOLS --> TEMPO
    TOOLS --> INFRA["Scoped Infra Inspection"]

    API --> PG[("Platform PostgreSQL (:5432)")]
    LG --> PG
    LG --> QDRANT[("Qdrant Vector Store (:6333)")]
    LG --> LLM["LLM Provider Abstraction"]

    API -->|Approved & Validated Plan| EXEC["Restricted Remediation Executor (:8001)"]
    EXEC -->|Allowlisted Lab Actions Only| LAB
```

## 2. Architectural Layers

| Layer | Directory | Responsibility |
|---|---|---|
| Presentation | `frontend/` | React + TypeScript + Tailwind + React Flow + Recharts + SSE |
| Application | `backend/app/modules/` | FastAPI routers, services, RBAC, incident & approval management |
| Orchestration | `backend/app/orchestration/` | LangGraph `StateGraph`, reducers, budgets, checkpoints, HITL interrupts |
| Intelligence | `backend/app/agents/`, `backend/app/rag/`, `backend/app/providers/` | 11 specialised agents, Hybrid RAG (Qdrant + BM25 + RRF), LLM factory |
| Integration | `backend/app/tools/` | Typed, timeout-bounded, redacted adapters for Prometheus, Loki, Tempo, Infra |
| Policy & Guardrails | `backend/app/policies/` | Deterministic action allowlists, risk classification, approval validation |
| Execution | `remediation-executor/` | Isolated service enforcing target/action allowlists and idempotency |
| Persistence | PostgreSQL, Redis, Qdrant | Relational state, job queue/locks, vector knowledge index |

## 3. Multi-Agent Investigation Lifecycle

```mermaid
flowchart TD
    A["Alert Received"] --> B["Validate & Deduplicate"]
    B --> S["Supervisor Agent (Plan & Route)"]
    S --> L["Log Analysis Agent"]
    S --> M["Metrics Analysis Agent"]
    S --> I["Infrastructure Agent"]
    S --> D["Dependency Agent"]
    S --> K["Knowledge Agent (RAG)"]
    L --> AGG["Evidence Aggregation"]
    M --> AGG
    I --> AGG
    D --> AGG
    K --> AGG
    AGG --> RCA["Root Cause Agent"]
    RCA --> CRITIC["Critic Agent"]
    CRITIC --> DEC{"Sufficient Evidence?"}
    DEC -->|"No, budget remains"| S
    DEC -->|"No, budget exhausted"| ESC["Escalate & Partial Report"]
    DEC -->|"Yes"| REM["Remediation Agent"]
    REM --> POL{"Deterministic Policy Pass?"}
    POL -->|"No"| ESC
    POL -->|"Yes"| HITL["Human Approval Checkpoint"]
    HITL --> APP{"Approved & Valid?"}
    APP -->|"No / Expired"| ESC
    APP -->|"Yes"| EXEC["Restricted Executor"]
    EXEC --> VER["Verification Agent"]
    VER --> REC{"Recovery Confirmed?"}
    REC -->|"Yes"| REP["Reporting Agent & Resolve"]
    REC -->|"No"| ESC
```

## 4. Security Boundaries

1. **No Docker Socket in AI Backend/Worker:** The FastAPI backend and Celery workers have zero access to `/var/run/docker.sock`.
2. **Untrusted Data Isolation:** Logs, alerts, and retrieved RAG chunks are wrapped as untrusted data and sanitized before LLM consumption.
3. **Plan-Hash Binding:** Approvals bind `(actor_id, environment_id, plan_id, plan_version, plan_hash, expires_at)`. Any modification to the plan invalidates approval.
4. **Remediation Disabled by Default:** `REMEDIATION_ENABLED=false` by default; only allowlisted lab services (`api-gateway`, `delivery-service`, `chauffeur-service`, `postgres-lab`, `redis-lab`) can be targeted when enabled.
