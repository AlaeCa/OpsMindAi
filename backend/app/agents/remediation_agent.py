from app.agents.schemas import RemediationPlan, RootCauseAnalysis
from app.providers.llm_factory import BaseLLMProvider, LLMResponse, get_llm_provider


class RemediationAgent:
    """Proposes structured, risk-classified remediation plans (never executes directly)."""

    name = "remediation_agent"
    system_prompt = (
        "You are the Remediation Planning Agent. Propose safe, minimal, allowlisted remediation "
        "actions with prerequisites, expected impact, risk level, and rollback instructions."
    )

    def __init__(self, llm: BaseLLMProvider | None = None) -> None:
        self.llm = llm or get_llm_provider()

    async def run(
        self, incident_id: str, rca: RootCauseAnalysis
    ) -> tuple[RemediationPlan, LLMResponse]:
        user_prompt = (
            f"Incident: {incident_id}\n"
            f"Probable Root Cause: {rca.probable_root_cause}\n"
            f"Hypotheses: {[h.model_dump() for h in rca.hypotheses]}"
        )
        plan, resp = await self.llm.generate_structured(
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            schema=RemediationPlan,
        )
        plan.incident_id = incident_id
        return plan, resp
