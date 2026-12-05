# Agent Design — OpsMind AI

## 11-Agent Architecture

| Agent | File | Responsibility | Bounded Tools |
|---|---|---|---|
| Supervisor | `app/agents/supervisor.py` | Plan investigation rounds, route, enforce budgets | None (orchestrator) |
| Log Analysis | `app/agents/log_agent.py` | Query Loki logs, redact secrets, flag injections | `LokiTool` |
| Metrics Analysis | `app/agents/metrics_agent.py` | Query Prometheus `up`, 5xx ratio, p95 latency | `PrometheusTool` |
| Infrastructure | `app/agents/infrastructure_agent.py` | Inspect container/service status via restricted adapter | `InfrastructureTool` |
| Dependency | `app/agents/dependency_agent.py` | Query Tempo traces & service dependency topology | `TracingTool` |
| Knowledge | `app/agents/knowledge_agent.py` | Hybrid RAG search over runbooks & verified incidents | `HybridRAGPipeline` |
| Root Cause | `app/agents/root_cause_agent.py` | Correlate evidence & output `RootCauseAnalysis` | Structured LLM |
| Critic | `app/agents/critic_agent.py` | Evaluate evidence sufficiency & trigger reinvestigation | Structured LLM |
| Remediation | `app/agents/remediation_agent.py` | Propose `RemediationPlan` (never executes) | Structured LLM |
| Verification | `app/agents/verification_agent.py` | Confirm post-remediation health & error-rate drop | `InfrastructureTool`, `PrometheusTool` |
| Reporting | `app/agents/reporting_agent.py` | Generate structured post-incident report | Deterministic |
