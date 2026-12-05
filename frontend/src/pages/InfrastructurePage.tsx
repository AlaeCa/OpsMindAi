import { Background, Controls, Edge, Node, ReactFlow } from "@xyflow/react";

const SERVICE_NODES: Node[] = [
  { id: "gw", position: { x: 250, y: 20 }, data: { label: "api-gateway (:8080)" }, style: { background: "#0f172a", color: "#38bdf8", border: "1px solid #0284c7" } },
  { id: "del", position: { x: 250, y: 140 }, data: { label: "delivery-service (:8081)" }, style: { background: "#0f172a", color: "#38bdf8", border: "1px solid #0284c7" } },
  { id: "chf", position: { x: 120, y: 260 }, data: { label: "chauffeur-service (:8082)" }, style: { background: "#0f172a", color: "#38bdf8", border: "1px solid #0284c7" } },
  { id: "rds", position: { x: 400, y: 260 }, data: { label: "redis-lab (:6379)" }, style: { background: "#0f172a", color: "#34d399", border: "1px solid #059669" } },
  { id: "pg", position: { x: 120, y: 380 }, data: { label: "postgres-lab (:5432)" }, style: { background: "#0f172a", color: "#34d399", border: "1px solid #059669" } },
];

const SERVICE_EDGES: Edge[] = [
  { id: "s1", source: "gw", target: "del", animated: true },
  { id: "s2", source: "del", target: "chf", animated: true },
  { id: "s3", source: "del", target: "rds", animated: true },
  { id: "s4", source: "chf", target: "pg", animated: true },
];

export function InfrastructurePage() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold">Infrastructure & Dependencies</h1>
        <p className="text-sm text-slate-400">Discovered service dependency map for the isolated simulation laboratory</p>
      </div>
      <div className="h-[520px] bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <ReactFlow nodes={SERVICE_NODES} edges={SERVICE_EDGES} fitView>
          <Background color="#1e293b" gap={16} />
          <Controls />
        </ReactFlow>
      </div>
    </div>
  );
}
