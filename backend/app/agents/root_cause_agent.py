from app.agents.schemas import EvidenceItem, RootCauseAnalysis
from app.providers.llm_factory import BaseLLMProvider, LLMResponse, get_llm_provider


class RootCauseAgent:
    """Correlates collected evidence to rank evidence-supported root cause hypotheses."""

    name = "root_cause_agent"
    system_prompt = (
        "You are the Root Cause Analysis Agent. Correlate logs, metrics, infrastructure status, "
        "dependencies, and runbooks. Distinguish symptoms from causes. Never fabricate telemetry."
    )

    def __init__(self, llm: BaseLLMProvider | None = None) -> None:
        self.llm = llm or get_llm_provider()

    async def run(
        self, alert_summary: str, evidence: list[EvidenceItem]
    ) -> tuple[RootCauseAnalysis, LLMResponse]:
        if not evidence:
            analysis = RootCauseAnalysis(
                hypotheses=[],
                probable_root_cause=None,
                missing_information=["No telemetry evidence collected yet"],
                requires_more_investigation=True,
            )
            return analysis, LLMResponse(content=analysis.model_dump_json(), parsed=analysis)

        evidence_text = "\n".join(
            f"- [{e.evidence_id}] ({e.source_type}/{e.service}): {e.summary} | {e.raw_excerpt[:200]}"
            for e in evidence
        )
        user_prompt = f"Alert: {alert_summary}\nCollected Evidence:\n{evidence_text}"
        return await self.llm.generate_structured(
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            schema=RootCauseAnalysis,
        )
