from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    """Normalized evidence record produced by an investigation agent."""

    evidence_id: str
    source_type: str
    service: str
    summary: str
    raw_excerpt: str = ""
    observed_at: str = ""


class EvidenceReference(BaseModel):
    evidence_id: str
    explanation: str


class RootCauseHypothesis(BaseModel):
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_evidence: list[EvidenceReference] = Field(default_factory=list)
    contradicting_evidence: list[EvidenceReference] = Field(default_factory=list)
    affected_services: list[str] = Field(default_factory=list)


class RootCauseAnalysis(BaseModel):
    hypotheses: list[RootCauseHypothesis] = Field(default_factory=list)
    probable_root_cause: str | None = None
    missing_information: list[str] = Field(default_factory=list)
    requires_more_investigation: bool = False


class CriticEvaluation(BaseModel):
    is_sufficient: bool
    consistency_score: float = Field(ge=0.0, le=1.0)
    gaps: list[str] = Field(default_factory=list)
    recommendation: str


class ActionType(StrEnum):
    START_SERVICE = "start_service"
    RESTART_SERVICE = "restart_service"
    REQUEST_MANUAL_FIX = "request_manual_fix"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RemediationAction(BaseModel):
    action_type: ActionType
    target_service: str
    justification: str


class RemediationPlan(BaseModel):
    incident_id: str
    summary: str
    actions: list[RemediationAction] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    expected_impact: str
    risk_level: RiskLevel
    rollback_plan: str | None = None
    verification_steps: list[str] = Field(default_factory=list)


class AgentExecutionOutput(BaseModel):
    """Standardized return envelope for any agent execution."""

    agent_name: str
    status: str = "completed"
    summary: str = ""
    findings: dict[str, Any] = Field(default_factory=dict)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    tool_calls_count: int = 0
    tokens_used: int = 0
    duration_ms: int = 0
    error: str | None = None
