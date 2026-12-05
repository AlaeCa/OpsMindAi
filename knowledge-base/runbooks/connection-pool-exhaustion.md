# Connection Pool Exhaustion & High Latency Runbook

## Symptoms
- `HikariPool-1 - Connection is not available, request timed out after 30000ms`
- `p95` latency exceeds 1.5s on `chauffeur-service`.

## Remediation
1. Inspect active database connections and container memory/CPU.
2. If transient leak or deadlock, execute `restart_service(target="chauffeur-service")`.
3. If persistent, escalate with `request_manual_fix` to tune pool size or fix unclosed transactions.
