import hashlib
import json

from app.agents.schemas import ActionType, RemediationPlan
from app.core.config import get_settings


def compute_plan_hash(plan: RemediationPlan, version: int = 1) -> str:
    """Compute a deterministic SHA-256 hash binding plan content and version."""
    payload = {
        "incident_id": plan.incident_id,
        "version": version,
        "summary": plan.summary,
        "risk_level": plan.risk_level.value,
        "actions": [a.model_dump(mode="json") for a in plan.actions],
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_action_allowlist(plan: RemediationPlan, environment: str) -> tuple[bool, list[str]]:
    """Enforce environment, service, and typed action allowlists deterministically."""
    settings = get_settings()
    violations: list[str] = []

    if environment not in settings.allowed_environments_set:
        violations.append(f"Environment '{environment}' is not in allowed remediation environments")

    for action in plan.actions:
        if action.action_type not in {
            ActionType.START_SERVICE,
            ActionType.RESTART_SERVICE,
            ActionType.REQUEST_MANUAL_FIX,
        }:
            violations.append(f"Prohibited action_type: {action.action_type}")
        if (
            action.action_type != ActionType.REQUEST_MANUAL_FIX
            and action.target_service not in settings.allowed_services_set
        ):
            violations.append(f"Target service '{action.target_service}' is not allowlisted")

    return len(violations) == 0, violations
