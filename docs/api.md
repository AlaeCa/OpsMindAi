# REST API Reference — OpsMind AI

Base prefix: `/api/v1` (plus `/health`, `/ready`, `/metrics`).

- **Auth:** `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `GET /auth/audit-logs`.
- **Infrastructure:** `POST /environments`, `GET /environments`, `GET /environments/{id}`, `GET /environments/{id}/services`, `GET /services/{id}/health`, `POST /integrations`, `POST /integrations/{id}/test`.
- **Alerts & Incidents:** `POST /webhooks/alertmanager`, `GET /alerts`, `POST /incidents`, `GET /incidents`, `GET /incidents/{id}`, `PATCH /incidents/{id}`, `POST /incidents/{id}/investigate`, `GET /incidents/{id}/timeline`, `GET /incidents/{id}/evidence`, `GET /incidents/{id}/events` (SSE), `GET /incidents/{id}/report`, `POST /incidents/{id}/verify`.
- **Investigations:** `GET /investigations/{id}`, `GET /investigations/{id}/agents`.
- **Remediation & Approvals:** `GET /incidents/{id}/remediation-plans`, `GET /remediation-plans`, `GET /remediation-plans/{id}`, `POST /remediation-plans/{id}/approve`, `POST /remediation-plans/{id}/reject`, `POST /remediation-plans/{id}/execute`.
- **Knowledge & Evaluation:** `POST /knowledge/documents`, `GET /knowledge/documents`, `POST /knowledge/search`, `POST /evaluations`, `GET /evaluations`, `GET /evaluations/{id}`, `GET /statistics`.
