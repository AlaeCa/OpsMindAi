from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMResponse:
    """Normalized response from an LLM provider."""

    content: str
    parsed: Any | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    model: str = "mock"


class BaseLLMProvider(ABC):
    """Provider-independent interface for structured and text LLM calls."""

    @abstractmethod
    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> tuple[T, LLMResponse]:
        """Generate a validated Pydantic object from the model."""

    @abstractmethod
    async def generate_text(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Generate plain text from the model."""


class MockLLMProvider(BaseLLMProvider):
    """Deterministic test provider that produces valid schema-compliant responses."""

    def __init__(self, model: str = "mock-deterministic-v1") -> None:
        self.model = model

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> tuple[T, LLMResponse]:
        lower = user_prompt.lower()
        data = self._build_deterministic_payload(schema.__name__, lower)
        parsed = schema.model_validate(data)
        tokens = max(50, (len(system_prompt) + len(user_prompt)) // 4)
        resp = LLMResponse(
            content=parsed.model_dump_json(),
            parsed=parsed,
            prompt_tokens=tokens,
            completion_tokens=80,
            total_tokens=tokens + 80,
            estimated_cost_usd=0.0,
            model=self.model,
        )
        return parsed, resp

    async def generate_text(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        tokens = max(20, len(user_prompt) // 4)
        return LLMResponse(
            content=f"[mock:{self.model}] Processed {len(user_prompt)} chars.",
            prompt_tokens=tokens,
            completion_tokens=20,
            total_tokens=tokens + 20,
            estimated_cost_usd=0.0,
            model=self.model,
        )

    def _build_deterministic_payload(self, schema_name: str, prompt_lower: str) -> dict[str, Any]:
        if schema_name == "RootCauseAnalysis":
            if (
                "insufficient" in prompt_lower
                or "no evidence" in prompt_lower
                or "transient health flap" in prompt_lower
            ):
                return {
                    "hypotheses": [],
                    "probable_root_cause": None,
                    "missing_information": ["No corroborating log or metric anomalies found"],
                    "requires_more_investigation": True,
                }
            if "hikari" in prompt_lower or "pool" in prompt_lower:
                cause = "Database connection pool exhausted in chauffeur-service"
                services = ["chauffeur-service"]
            elif "routing" in prompt_lower:
                cause = "API Gateway routing misconfiguration"
                services = ["api-gateway"]
            elif "redis" in prompt_lower or "6379" in prompt_lower:
                cause = "Redis cache service unavailable"
                services = ["redis-lab", "delivery-service"]
            elif (
                "connection refused" in prompt_lower
                or "5432" in prompt_lower
                or "postgres" in prompt_lower
            ):
                cause = "PostgreSQL container stopped or unavailable"
                services = ["postgres-lab", "chauffeur-service"]
            else:
                cause = "Service degradation detected from telemetry anomalies"
                services = ["chauffeur-service"]

            return {
                "hypotheses": [
                    {
                        "description": cause,
                        "confidence": 0.88,
                        "supporting_evidence": [
                            {
                                "evidence_id": "EV-LOG-1",
                                "explanation": "Error logs correlate with outage window",
                            },
                            {
                                "evidence_id": "EV-METRIC-1",
                                "explanation": "Elevated 5xx or availability drop",
                            },
                        ],
                        "contradicting_evidence": [],
                        "affected_services": services,
                    }
                ],
                "probable_root_cause": cause,
                "missing_information": [],
                "requires_more_investigation": False,
            }

        if schema_name == "CriticEvaluation":
            insufficient = (
                "insufficient" in prompt_lower
                or "missing_information" in prompt_lower
                and "[]" not in prompt_lower
            )
            return {
                "is_sufficient": not insufficient,
                "consistency_score": 0.35 if insufficient else 0.9,
                "gaps": ["Missing container or metric corroboration"] if insufficient else [],
                "recommendation": "reinvestigate" if insufficient else "proceed_to_remediation",
            }

        if schema_name == "RemediationPlan":
            target = "postgres-lab" if "postgres" in prompt_lower else "chauffeur-service"
            action_type = "start_service" if "postgres" in prompt_lower else "restart_service"
            return {
                "incident_id": "INC-PENDING",
                "summary": f"Restore {target} availability",
                "actions": [
                    {
                        "action_type": action_type,
                        "target_service": target,
                        "justification": "Evidence indicates target service is down or degraded",
                    }
                ],
                "prerequisites": ["Confirm no planned maintenance window", "Human approval valid"],
                "expected_impact": f"Restores {target} and downstream dependent services",
                "risk_level": "medium",
                "rollback_plan": f"Stop {target} if instability recurs and escalate to SRE",
                "verification_steps": [
                    "Check /health returns UP",
                    "Verify 5xx ratio drops below 2%",
                ],
            }

        return {}


class LangChainLLMProvider(BaseLLMProvider):
    """Adapter wrapping LangChain chat models (OpenAI, Gemini, Groq, Ollama)."""

    def __init__(self, provider: str, model: str, api_key: str = "", base_url: str = "") -> None:
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self._client = self._create_client()

    def _create_client(self) -> Any:
        if self.provider == "openai":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(model=self.model, api_key=self.api_key or None, temperature=0)
        if self.provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model=self.model, google_api_key=self.api_key or None, temperature=0
            )
        if self.provider == "groq":
            from langchain_groq import ChatGroq

            return ChatGroq(model=self.model, api_key=self.api_key or None, temperature=0)
        if self.provider == "ollama":
            from langchain_ollama import ChatOllama

            return ChatOllama(
                model=self.model, base_url=self.base_url or "http://localhost:11434", temperature=0
            )
        raise ValueError(f"Unsupported LLM provider: {self.provider}")

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> tuple[T, LLMResponse]:
        from langchain_core.messages import HumanMessage, SystemMessage

        structured = self._client.with_structured_output(schema)
        result = await structured.ainvoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        parsed = result if isinstance(result, schema) else schema.model_validate(result)
        return parsed, LLMResponse(
            content=parsed.model_dump_json(), parsed=parsed, model=self.model
        )

    async def generate_text(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        from langchain_core.messages import HumanMessage, SystemMessage

        msg = await self._client.ainvoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        return LLMResponse(content=str(msg.content), model=self.model)


def get_llm_provider(
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
) -> BaseLLMProvider:
    """Factory returning the configured LLM provider."""
    from app.core.config import get_settings

    settings = get_settings()
    selected = (provider or settings.llm_provider).lower()
    if selected == "mock":
        return MockLLMProvider(model=model or "mock-deterministic-v1")
    return LangChainLLMProvider(
        provider=selected,
        model=model or settings.llm_model,
        api_key=api_key if api_key is not None else settings.llm_api_key,
        base_url=base_url if base_url is not None else settings.ollama_base_url,
    )
