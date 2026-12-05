# Redis Unavailable Runbook

## Symptoms
- `RedisConnectionException: Unable to connect to redis-lab:6379` in `delivery-service` logs.
- `delivery-service` `/health` reports `DEGRADED`.
- Elevated database read latency due to cache misses.

## Remediation
1. Execute `start_service(target="redis-lab")` via the restricted remediation executor.
2. Confirm `delivery-service` `/health` returns `UP`.
