from datetime import UTC, datetime


def validate_approval_record(
    *,
    decision: str,
    approved_plan_hash: str,
    current_plan_hash: str,
    approved_version: int,
    current_version: int,
    expires_at: datetime,
    now: datetime | None = None,
) -> tuple[bool, str]:
    """Validate that an approval is active, unexpired, and bound to the exact plan hash & version."""
    current_time = now or datetime.now(UTC)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if decision.lower() != "approved":
        return False, f"Approval decision is '{decision}', not 'approved'"
    if current_time >= expires_at:
        return False, "Approval has expired"
    if approved_version != current_version:
        return (
            False,
            f"Plan version mismatch: approved v{approved_version}, current v{current_version}",
        )
    if approved_plan_hash != current_plan_hash:
        return False, "Plan hash mismatch: plan was modified after approval"
    return True, "Approval valid"
