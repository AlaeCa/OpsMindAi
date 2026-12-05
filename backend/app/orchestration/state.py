from operator import add
from typing import Annotated, Any, TypedDict


def merge_evidence(
    existing: list[dict[str, Any]], incoming: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Reducer that deduplicates evidence items by stable evidence_id."""
    by_id: dict[str, dict[str, Any]] = {
        str(item.get("evidence_id")): item for item in (existing or []) if item.get("evidence_id")
    }
    for item in incoming or []:
        eid = str(item.get("evidence_id", ""))
        if eid and eid not in by_id:
            by_id[eid] = item
    return list(by_id.values())


class IncidentState(TypedDict, total=False):
    incident_id: str
    environment_id: str
    alert: dict[str, Any]
    severity: str
    affected_services: list[str]
    investigation_plan: list[dict[str, Any]]
    evidence: Annotated[list[dict[str, Any]], merge_evidence]
    logs_analysis: dict[str, Any]
    metrics_analysis: dict[str, Any]
    infrastructure_analysis: dict[str, Any]
    dependency_analysis: dict[str, Any]
    retrieved_runbooks: list[dict[str, Any]]
    hypotheses: list[dict[str, Any]]
    probable_root_cause: dict[str, Any] | None
    critic_feedback: dict[str, Any]
    remediation_plan: dict[str, Any]
    policy_validation: dict[str, Any]
    approval_status: str
    execution_result: dict[str, Any]
    verification_result: dict[str, Any]
    investigation_attempts: int
    agent_calls: Annotated[int, add]
    tool_calls: Annotated[int, add]
    token_usage: Annotated[int, add]
    errors: Annotated[list[str], add]
    final_report: dict[str, Any]
    status: str
