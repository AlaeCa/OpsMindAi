# PostgreSQL Unavailable Runbook

## Symptoms
- `PSQLException: Connection to postgres-lab:5432 refused` in `chauffeur-service` logs.
- `chauffeur-service` `/health` returns HTTP 503.
- Cascading HTTP 502 errors in `delivery-service` and `api-gateway`.
- Prometheus `up{job="chauffeur-service"}` or `postgres-lab` drops to `0`, 5xx error ratio spikes above 15%.

## Root Cause
The `postgres-lab` container is stopped, crashed, or unreachable on port 5432.

## Remediation
1. Verify no maintenance window is active.
2. Execute `start_service(target="postgres-lab")` via the restricted remediation executor.
3. Wait 15 seconds and verify `chauffeur-service` `/health` returns `UP` and HTTP 5xx ratio drops below 2%.
