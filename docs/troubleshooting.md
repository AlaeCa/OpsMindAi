# Troubleshooting Guide — OpsMind AI

- **Qdrant connection refused in local tests:** `HybridRAGPipeline` automatically falls back to in-memory Qdrant (`:memory:`) when `QDRANT_URL` is unreachable.
- **Remediation returns 403:** Verify `REMEDIATION_ENABLED=true`, target is in `ALLOWED_REMEDIATION_SERVICES`, and environment is in `ALLOWED_REMEDIATION_ENVIRONMENTS`.
- **Approval returns 409 Conflict:** Check that `plan_hash`, `plan_version`, and `expires_at` match the latest plan and have not expired.
