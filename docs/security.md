# Security & Guardrails — OpsMind AI

1. **Authentication & RBAC:** JWT access/refresh tokens (`PyJWT`), bcrypt password hashing, role-based access (`admin`, `sre`, `devops`, `developer`, `viewer`), and per-IP rate limiting.
2. **No Docker Socket in AI Backend/Worker:** Neither `backend` nor `worker` mounts `/var/run/docker.sock`.
3. **Isolated Remediation Executor (`remediation-executor/`):** Enforces service-token auth, `REMEDIATION_ENABLED=false` default, environment allowlist (`development,lab`), service allowlist, typed action allowlist (`start_service`, `restart_service`), and idempotency keys.
4. **Plan-Hash & Expiry Binding:** Approvals bind `(plan_id, plan_version, plan_hash, expires_at)`. Any modification to the plan invalidates approval.
5. **Prompt Injection & Secret Redaction:** `app/core/redaction.py` redacts Bearer tokens, passwords, JWTs, and DSNs, and wraps external logs/RAG chunks in `[UNTRUSTED_DATA ...]` delimiters.
