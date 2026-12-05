from datetime import UTC, datetime
from typing import Any


class ReportingAgent:
    """Generates structured post-incident reports from investigation state."""

    name = "reporting_agent"

    def generate(self, state: dict[str, Any]) -> dict[str, Any]:
        return {
            "incident_id": state.get("incident_id"),
            "environment_id": state.get("environment_id"),
            "severity": state.get("severity", "medium"),
            "status": state.get("status", "escalated"),
            "affected_services": state.get("affected_services", []),
            "probable_root_cause": state.get("probable_root_cause"),
            "hypotheses": state.get("hypotheses", []),
            "evidence_count": len(state.get("evidence", [])),
            "remediation_plan": state.get("remediation_plan"),
            "approval_status": state.get("approval_status", "not_requested"),
            "execution_result": state.get("execution_result"),
            "verification_result": state.get("verification_result"),
            "tool_calls": state.get("tool_calls", 0),
            "token_usage": state.get("token_usage", 0),
            "generated_at": datetime.now(UTC).isoformat(),
        }
