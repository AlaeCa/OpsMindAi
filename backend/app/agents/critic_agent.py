from app.agents.schemas import CriticEvaluation, EvidenceItem, RootCauseAnalysis
from app.providers.llm_factory import BaseLLMProvider, LLMResponse, get_llm_provider


class CriticAgent:
    """Evaluates diagnosis quality, evidence sufficiency, and hypothesis consistency."""

    name = "critic_agent"
    system_prompt = (
        "You are the Critic Agent. Verify whether the root cause hypotheses are supported "
        "by collected evidence and identify gaps requiring reinvestigation."
    )

    def __init__(self, llm: BaseLLMProvider | None = None) -> None:
        self.llm = llm or get_llm_provider()

    async def run(
        self, rca: RootCauseAnalysis, evidence: list[EvidenceItem]
    ) -> tuple[CriticEvaluation, LLMResponse]:
        if not evidence or rca.requires_more_investigation or not rca.probable_root_cause:
            eval_res = CriticEvaluation(
                is_sufficient=False,
                consistency_score=0.2,
                gaps=rca.missing_information or ["Insufficient corroborating evidence"],
                recommendation="reinvestigate",
            )
            return eval_res, LLMResponse(content=eval_res.model_dump_json(), parsed=eval_res)

        user_prompt = (
            f"Probable Root Cause: {rca.probable_root_cause}\n"
            f"Evidence Count: {len(evidence)}\n"
            f"Missing Info: {rca.missing_information}"
        )
        return await self.llm.generate_structured(
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            schema=CriticEvaluation,
        )
