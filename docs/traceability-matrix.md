# CDC Traceability Matrix — OpsMind AI

| CDC Requirement | Implementation | Verification |
|---|---|---|
| FR01 Auth & RBAC | `backend/app/core/security.py`, `app/modules/auth/router.py` | `tests/integration/test_api_workflow.py` |
| FR02 Infrastructure & Dependencies | `app/modules/environments/router.py`, `app/tools/infrastructure_tool.py` | `tests/unit/test_phase2_tools_and_agents.py` |
| FR03 Alertmanager & Deduplication | `app/modules/alerts/router.py`, `uq_alert_dedup` | `tests/integration/test_api_workflow.py` |
| FR04 Incident Lifecycle & SSE | `app/modules/incidents/router.py`, `service.py` | `tests/integration/test_api_workflow.py` |
| FR06–07 Multi-Agent LangGraph | `app/orchestration/graph.py`, `state.py`, `budgets.py`, `app/agents/*` | `tests/unit/test_phase3_4_orchestration_and_rag.py` |
| FR08 Controlled Remediation | `app/policies/*`, `app/modules/approvals/router.py`, `remediation-executor/` | `tests/security/test_security_guardrails.py`, `remediation-executor/tests/` |
| FR09 Agentic Hybrid RAG | `app/rag/embeddings.py`, `ingestion.py`, `pipeline.py` | `tests/unit/test_phase3_4_orchestration_and_rag.py` |
| Section 17 Simulation Lab | `simulation-lab/services/*`, `scenarios/*` | `simulation-lab/scenarios/scenarios.json` |
| Section 18 Frontend | `frontend/src/pages/*`, `components/Layout.tsx` | `npm run lint && npm run build` |
| Section 21 Evaluation | `app/evaluation/runner.py`, `datasets/evaluation/eval_cases.json` | Executed 50-case benchmark |
