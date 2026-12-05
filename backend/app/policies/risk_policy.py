from app.agents.schemas import RemediationPlan, RiskLevel
from app.policies.action_policy import compute_plan_hash, validate_action_allowlist


def evaluate_remediation_policy(plan: RemediationPlan, environment: str, version: int = 1) -> dict:
    """Run all deterministic policy checks on a proposed RemediationPlan."""
    allowed, violations = validate_action_allowlist(plan, environment)
    if plan.risk_level == RiskLevel.HIGH:
        violations.append(
            "High-risk plans require manual intervention rather than automated execution"
        )
        allowed = False

    return {
        "passed": allowed,
        "violations": violations,
        "plan_hash": compute_plan_hash(plan, version=version),
        "plan_version": version,
        "requires_human_approval": True,
    }
