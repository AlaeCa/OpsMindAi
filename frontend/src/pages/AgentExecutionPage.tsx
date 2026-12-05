import { Background, Controls, Edge, Node, ReactFlow } from "@xyflow/react";

const AGENT_NODES: Node[] = [
  { id: "sup", position: { x: 300, y: 20 }, data: { label: "Supervisor Agent" }, style: { background: "#0f172a", color: "#38bdf8", border: "1px solid #0284c7" } },
  { id: "log", position: { x: 20, y: 140 }, data: { label: "Log Agent (Loki)" }, style: { background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" } },
  { id: "met", position: { x: 180, y: 140 }, data: { label: "Metrics Agent (Prom)" }, style: { background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" } },
  { id: "inf", position: { x: 340, y: 140 }, data: { label: "Infra Agent" }, style: { background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" } },
  { id: "dep", position: { x: 500, y: 140 }, data: { label: "Dependency Agent" }, style: { background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" } },
  { id: "kno", position: { x: 660, y: 140 }, data: { label: "Knowledge Agent (RAG)" }, style: { background: "#0f172a", color: "#e2e8f0", border: "1px solid #334155" } },
  { id: "rca", position: { x: 300, y: 260 }, data: { label: "Root Cause Agent" }, style: { background: "#0f172a", color: "#fbbf24", border: "1px solid #d97706" } },
  { id: "crit", position: { x: 300, y: 360 }, data: { label: "Critic Agent" }, style: { background: "#0f172a", color: "#a78bfa", border: "1px solid #7c3aed" } },
  { id: "rem", position: { x: 300, y: 460 }, data: { label: "Remediation + Policy + HITL" }, style: { background: "#0f172a", color: "#34d399", border: "1px solid #059669" } },
  { id: "ver", position: { x: 300, y: 560 }, data: { label: "Verification & Reporting" }, style: { background: "#0f172a", color: "#34d399", border: "1px solid #059669" } },
];

const AGENT_EDGES: Edge[] = [
  { id: "e1", source: "sup", target: "log", animated: true },
  { id: "e2", source: "sup", target: "met", animated: true },
  { id: "e3", source: "sup", target: "inf", animated: true },
  { id: "e4", source: "sup", target: "dep", animated: true },
  { id: "e5", source: "sup", target: "kno", animated: true },
  { id: "e6", source: "log", target: "rca" },
  { id: "e7", source: "met", target: "rca" },
  { id: "e8", source: "inf", target: "rca" },
  { id: "e9", source: "dep", target: "rca" },
  { id: "e10", source: "kno", target: "rca" },
  { id: "e11", source: "rca", target: "crit" },
  { id: "e12", source: "crit", target: "rem" },
  { id: "e13", source: "rem", target: "ver" },
];

export function AgentExecutionPage() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold">Multi-Agent Workflow Graph</h1>
        <p className="text-sm text-slate-400">LangGraph stateful orchestration topology with bounded critic loop & HITL</p>
      </div>
      <div className="h-[640px] bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <ReactFlow nodes={AGENT_NODES} edges={AGENT_EDGES} fitView>
          <Background color="#1e293b" gap={16} />
          <Controls />
        </ReactFlow>
      </div>
    </div>
  );
}
