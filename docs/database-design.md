# Database Design — OpsMind AI

Relational persistence is implemented in `backend/app/core/models.py` using SQLAlchemy 2.0 async models and managed via Alembic (`backend/migrations/`).

```mermaid
erDiagram
    ENVIRONMENT ||--o{ SERVICE : contains
    ENVIRONMENT ||--o{ INCIDENT : hosts
    ENVIRONMENT ||--o{ MONITORING_INTEGRATION : configures
    INCIDENT ||--o{ ALERT : groups
    INCIDENT ||--o{ INVESTIGATION_RUN : investigated_by
    INVESTIGATION_RUN ||--o{ AGENT_RUN : contains
    AGENT_RUN ||--o{ TOOL_CALL : invokes
    INCIDENT ||--o{ EVIDENCE : collects
    INCIDENT ||--o{ ROOT_CAUSE_HYPOTHESIS : has
    INCIDENT ||--o{ REMEDIATION_PLAN : proposes
    REMEDIATION_PLAN ||--o{ REMEDIATION_ACTION : contains
    REMEDIATION_PLAN ||--o{ APPROVAL : requires
    USER ||--o{ APPROVAL : decides
    REMEDIATION_ACTION ||--o{ EXECUTION_RESULT : records
    INCIDENT ||--o{ VERIFICATION_RESULT : checks
    INCIDENT ||--o{ INCIDENT_REPORT : documents
```

Key constraints:
- **Alert Deduplication:** `uq_alert_dedup` on `(environment_id, fingerprint, status)`.
- **Action Idempotency:** `idempotency_key` unique constraint on `remediation_actions`.
- **UTC Timestamps** on all lifecycle and audit records.
