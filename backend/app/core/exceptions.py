class OpsMindError(Exception):
    """Base domain exception for OpsMind AI."""


class ValidationError(OpsMindError):
    """Raised when input or contract validation fails."""


class AuthenticationError(OpsMindError):
    """Raised when authentication fails."""


class AuthorizationError(OpsMindError):
    """Raised when RBAC or environment scope denies access."""


class NotFoundError(OpsMindError):
    """Raised when a requested resource does not exist."""


class ConflictError(OpsMindError):
    """Raised on duplicate execution, stale plan hash, or lock conflict."""


class PolicyViolationError(OpsMindError):
    """Raised when a deterministic remediation policy blocks an action."""


class ToolExecutionError(OpsMindError):
    """Raised when a tool adapter fails after bounded retries."""


class BudgetExhaustedError(OpsMindError):
    """Raised when an investigation exceeds round, agent, tool, or time budgets."""
