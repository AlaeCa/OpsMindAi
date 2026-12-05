from dataclasses import dataclass, field
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.critic_agent import CriticAgent
from app.agents.dependency_agent import DependencyAgent
from app.agents.infrastructure_agent import InfrastructureAgent
from app.agents.knowledge_agent import KnowledgeAgent
from app.agents.log_agent import LogAnalysisAgent
from app.agents.metrics_agent import MetricsAnalysisAgent
from app.agents.remediation_agent import RemediationAgent
from app.agents.reporting_agent import ReportingAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.agents.schemas import EvidenceItem, RemediationPlan, RootCauseAnalysis
from app.agents.supervisor import SupervisorAgent
from app.agents.verification_agent import VerificationAgent
from app.orchestration.budgets import budget_remaining
from app.orchestration.state import IncidentState
from app.policies.risk_policy import evaluate_remediation_policy
from app.providers.llm_factory import BaseLLMProvider, get_llm_provider
from app.rag.pipeline import HybridRAGPipeline


@dataclass
class InvestigationDeps:
    """Dependency container for the LangGraph investigation workflow."""

    llm: BaseLLMProvider = field(default_factory=get_llm_provider)
    log_agent: LogAnalysisAgent = field(default_factory=LogAnalysisAgent)
    metrics_agent: MetricsAnalysisAgent = field(default_factory=MetricsAnalysisAgent)
    infra_agent: InfrastructureAgent = field(default_factory=InfrastructureAgent)
    dependency_agent: DependencyAgent = field(default_factory=DependencyAgent)
    rag_pipeline: HybridRAGPipeline = field(default_factory=HybridRAGPipeline)
    supervisor: SupervisorAgent = field(default_factory=SupervisorAgent)
    verification_agent: VerificationAgent = field(default_factory=VerificationAgent)
    reporting_agent: ReportingAgent = field(default_factory=ReportingAgent)
    executor_fn: Any = None  # Async callable(plan_dict, environment) -> dict


def build_investigation_graph(deps: InvestigationDeps | None = None, checkpointer: Any = None):
    """Build and compile the stateful LangGraph multi-agent investigation workflow."""
    d = deps or InvestigationDeps()
    knowledge_agent = KnowledgeAgent(d.rag_pipeline)
    rca_agent = RootCauseAgent(d.llm)
    critic_agent = CriticAgent(d.llm)
    remediation_agent = RemediationAgent(d.llm)

    async def supervisor_node(state: IncidentState) -> dict[str, Any]:
        attempts = state.get("investigation_attempts", 0) + 1
        services = state.get("affected_services", [])
        plan_out = d.supervisor.plan(services, attempts)
        return {
            "investigation_attempts": attempts,
            "investigation_plan": [plan_out.findings],
            "status": "investigating",
            "agent_calls": 1,
        }

    async def log_node(state: IncidentState) -> dict[str, Any]:
        out = await d.log_agent.run(state.get("affected_services", []))
        return {
            "logs_analysis": out.findings,
            "evidence": [e.model_dump() for e in out.evidence],
            "agent_calls": 1,
            "tool_calls": out.tool_calls_count,
        }

    async def metrics_node(state: IncidentState) -> dict[str, Any]:
        out = await d.metrics_agent.run(state.get("affected_services", []))
        return {
            "metrics_analysis": out.findings,
            "evidence": [e.model_dump() for e in out.evidence],
            "agent_calls": 1,
            "tool_calls": out.tool_calls_count,
        }

    async def infra_node(state: IncidentState) -> dict[str, Any]:
        env = state.get("environment_id", "development")
        out = await d.infra_agent.run(state.get("affected_services", []), environment=env)
        return {
            "infrastructure_analysis": out.findings,
            "evidence": [e.model_dump() for e in out.evidence],
            "agent_calls": 1,
            "tool_calls": out.tool_calls_count,
        }

    async def dependency_node(state: IncidentState) -> dict[str, Any]:
        out = await d.dependency_agent.run(state.get("affected_services", []))
        return {
            "dependency_analysis": out.findings,
            "evidence": [e.model_dump() for e in out.evidence],
            "agent_calls": 1,
            "tool_calls": out.tool_calls_count,
        }

    async def knowledge_node(state: IncidentState) -> dict[str, Any]:
        alert = state.get("alert", {})
        services = state.get("affected_services", [])
        query = f"{alert.get('summary', '')} {' '.join(services)}".strip() or "service failure"
        out = await knowledge_agent.run(
            query=query,
            service=services[0] if services else None,
            environment=state.get("environment_id", "development"),
        )
        return {
            "retrieved_runbooks": out.findings.get("documents", []),
            "evidence": [e.model_dump() for e in out.evidence],
            "agent_calls": 1,
            "tool_calls": out.tool_calls_count,
        }

    async def aggregate_node(state: IncidentState) -> dict[str, Any]:
        return {"status": "aggregating_evidence"}

    async def root_cause_node(state: IncidentState) -> dict[str, Any]:
        evidence_items = [EvidenceItem.model_validate(e) for e in state.get("evidence", [])]
        summary = str(state.get("alert", {}).get("summary", "Infrastructure alert"))
        rca, llm_resp = await rca_agent.run(summary, evidence_items)
        return {
            "hypotheses": [h.model_dump() for h in rca.hypotheses],
            "probable_root_cause": rca.model_dump(),
            "agent_calls": 1,
            "token_usage": llm_resp.total_tokens,
            "status": "diagnosed" if rca.probable_root_cause else "investigating",
        }

    async def critic_node(state: IncidentState) -> dict[str, Any]:
        evidence_items = [EvidenceItem.model_validate(e) for e in state.get("evidence", [])]
        rca = RootCauseAnalysis.model_validate(state.get("probable_root_cause") or {})
        critic_eval, llm_resp = await critic_agent.run(rca, evidence_items)
        return {
            "critic_feedback": critic_eval.model_dump(),
            "agent_calls": 1,
            "token_usage": llm_resp.total_tokens,
        }

    def route_after_critic(state: IncidentState) -> str:
        feedback = state.get("critic_feedback", {})
        if feedback.get("is_sufficient"):
            return "remediation_plan"
        if budget_remaining(state):
            return "supervisor"
        return "escalate"

    async def remediation_plan_node(state: IncidentState) -> dict[str, Any]:
        rca = RootCauseAnalysis.model_validate(state.get("probable_root_cause") or {})
        plan, llm_resp = await remediation_agent.run(state.get("incident_id", "INC-UNKNOWN"), rca)
        return {
            "remediation_plan": plan.model_dump(mode="json"),
            "agent_calls": 1,
            "token_usage": llm_resp.total_tokens,
        }

    async def policy_check_node(state: IncidentState) -> dict[str, Any]:
        plan = RemediationPlan.model_validate(state["remediation_plan"])
        env = state.get("environment_id", "development")
        validation = evaluate_remediation_policy(plan, environment=env)
        return {
            "policy_validation": validation,
            "status": "awaiting_approval" if validation["passed"] else "escalated",
        }

    def route_after_policy(state: IncidentState) -> str:
        if state.get("policy_validation", {}).get("passed"):
            return "approval_checkpoint"
        return "escalate"

    async def approval_checkpoint_node(state: IncidentState) -> dict[str, Any]:
        decision_payload = interrupt(
            {
                "incident_id": state.get("incident_id"),
                "remediation_plan": state.get("remediation_plan"),
                "policy_validation": state.get("policy_validation"),
            }
        )
        decision = str((decision_payload or {}).get("decision", "rejected")).lower()
        return {
            "approval_status": decision,
            "status": "remediating" if decision == "approved" else "escalated",
        }

    def route_after_approval(state: IncidentState) -> str:
        return "execute_remediation" if state.get("approval_status") == "approved" else "escalate"

    async def execute_remediation_node(state: IncidentState) -> dict[str, Any]:
        plan = state.get("remediation_plan", {})
        env = state.get("environment_id", "development")
        if d.executor_fn is not None:
            result = await d.executor_fn(plan, env)
        else:
            result = {"status": "skipped", "reason": "No executor configured (dry-run)"}
        return {"execution_result": result, "status": "verifying"}

    async def verify_recovery_node(state: IncidentState) -> dict[str, Any]:
        services = state.get("affected_services", [])
        env = state.get("environment_id", "development")
        ver = await d.verification_agent.run(services, environment=env)
        return {
            "verification_result": ver,
            "status": "resolved" if ver.get("recovered") else "escalated",
        }

    async def escalate_node(state: IncidentState) -> dict[str, Any]:
        return {"status": "escalated"}

    async def reporting_node(state: IncidentState) -> dict[str, Any]:
        report = d.reporting_agent.generate(dict(state))
        return {"final_report": report, "agent_calls": 1}

    builder = StateGraph(IncidentState)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("log_agent", log_node)
    builder.add_node("metrics_agent", metrics_node)
    builder.add_node("infrastructure_agent", infra_node)
    builder.add_node("dependency_agent", dependency_node)
    builder.add_node("knowledge_agent", knowledge_node)
    builder.add_node("aggregate_evidence", aggregate_node)
    builder.add_node("root_cause", root_cause_node)
    builder.add_node("critic", critic_node)
    builder.add_node("remediation_plan", remediation_plan_node)
    builder.add_node("policy_check", policy_check_node)
    builder.add_node("approval_checkpoint", approval_checkpoint_node)
    builder.add_node("execute_remediation", execute_remediation_node)
    builder.add_node("verify_recovery", verify_recovery_node)
    builder.add_node("escalate", escalate_node)
    builder.add_node("reporting", reporting_node)

    builder.add_edge(START, "supervisor")
    for worker in [
        "log_agent",
        "metrics_agent",
        "infrastructure_agent",
        "dependency_agent",
        "knowledge_agent",
    ]:
        builder.add_edge("supervisor", worker)
        builder.add_edge(worker, "aggregate_evidence")

    builder.add_edge("aggregate_evidence", "root_cause")
    builder.add_edge("root_cause", "critic")
    builder.add_conditional_edges(
        "critic",
        route_after_critic,
        {
            "remediation_plan": "remediation_plan",
            "supervisor": "supervisor",
            "escalate": "escalate",
        },
    )
    builder.add_edge("remediation_plan", "policy_check")
    builder.add_conditional_edges(
        "policy_check",
        route_after_policy,
        {"approval_checkpoint": "approval_checkpoint", "escalate": "escalate"},
    )
    builder.add_conditional_edges(
        "approval_checkpoint",
        route_after_approval,
        {"execute_remediation": "execute_remediation", "escalate": "escalate"},
    )
    builder.add_edge("execute_remediation", "verify_recovery")
    builder.add_edge("verify_recovery", "reporting")
    builder.add_edge("escalate", "reporting")
    builder.add_edge("reporting", END)

    return builder.compile(checkpointer=checkpointer or MemorySaver())
