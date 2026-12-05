from app.agents.schemas import AgentExecutionOutput


class SupervisorAgent:
    """Plans incident investigations, selects target agents, and enforces budgets."""

    name = "supervisor"
    system_prompt = (
        "You are the Supervisor Agent. Coordinate specialized investigation agents "
        "within strict round, agent-call, and tool-call budgets."
    )

    def plan(self, affected_services: list[str], round_num: int) -> AgentExecutionOutput:
        agents_to_run = [
            "log_agent",
            "metrics_agent",
            "infrastructure_agent",
            "dependency_agent",
            "knowledge_agent",
        ]
        return AgentExecutionOutput(
            agent_name=self.name,
            summary=f"Round {round_num}: dispatching {len(agents_to_run)} parallel agents for {affected_services}",
            findings={
                "round": round_num,
                "selected_agents": agents_to_run,
                "services": affected_services,
            },
        )
