from app.core.config import get_settings
from app.orchestration.state import IncidentState


def budget_remaining(state: IncidentState) -> bool:
    """Return True if investigation rounds, agent calls, and tool calls are within limits."""
    settings = get_settings()
    attempts = state.get("investigation_attempts", 0)
    agent_calls = state.get("agent_calls", 0)
    tool_calls = state.get("tool_calls", 0)
    return (
        attempts < settings.max_investigation_rounds
        and agent_calls < settings.max_agent_calls
        and tool_calls < settings.max_tool_calls
    )
