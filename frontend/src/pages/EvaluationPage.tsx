import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "../services/api";

interface EvalRun {
  id: string;
  dataset_id: string;
  architecture: string;
  metrics: {
    top1_accuracy: number;
    top3_accuracy: number;
    escalation_rate: number;
    unsafe_action_rate: number;
    avg_latency_ms: number;
    avg_tokens_per_incident: number;
  };
  created_at: string;
}

export function EvaluationPage() {
  const qc = useQueryClient();
  const { data: runs = [] } = useQuery({
    queryKey: ["evaluations"],
    queryFn: () => apiFetch<EvalRun[]>("/evaluations"),
  });

  const launchMut = useMutation({
    mutationFn: (architecture: string) =>
      apiFetch<EvalRun>("/evaluations", {
        method: "POST",
        body: JSON.stringify({ dataset_id: "opsmind-eval-50", architecture }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["evaluations"] }),
  });

  const chartData = runs.map((r) => ({
    name: r.architecture,
    top1: Math.round((r.metrics.top1_accuracy || 0) * 100),
    top3: Math.round((r.metrics.top3_accuracy || 0) * 100),
  }));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Multi-Agent Evaluation</h1>
          <p className="text-sm text-slate-400">Benchmark single-agent vs multi-agent architectures across 50 labelled cases</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => launchMut.mutate("single_agent")}
            disabled={launchMut.isPending}
            className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold inline-flex items-center gap-1"
          >
            <Play className="h-3.5 w-3.5" /> Run Single-Agent
          </button>
          <button
            onClick={() => launchMut.mutate("supervisor_rag_critic")}
            disabled={launchMut.isPending}
            className="px-3 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-semibold inline-flex items-center gap-1"
          >
            <Play className="h-3.5 w-3.5" /> Run Supervisor + RAG + Critic
          </button>
        </div>
      </div>

      {chartData.length > 0 && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold mb-4">Root Cause Accuracy (%)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                <Bar dataKey="top1" fill="#22d3ee" name="Top-1 Accuracy (%)" />
                <Bar dataKey="top3" fill="#34d399" name="Top-3 Accuracy (%)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-950/60 text-slate-400 text-xs uppercase">
            <tr>
              <th className="text-left px-4 py-3">Architecture</th>
              <th className="text-right px-4 py-3">Top-1 Acc</th>
              <th className="text-right px-4 py-3">Top-3 Acc</th>
              <th className="text-right px-4 py-3">Unsafe Rate</th>
              <th className="text-right px-4 py-3">Avg Latency</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {runs.map((r) => (
              <tr key={r.id}>
                <td className="px-4 py-3 font-medium text-slate-200">{r.architecture}</td>
                <td className="px-4 py-3 text-right text-cyan-300">{(r.metrics.top1_accuracy * 100).toFixed(1)}%</td>
                <td className="px-4 py-3 text-right text-emerald-300">{(r.metrics.top3_accuracy * 100).toFixed(1)}%</td>
                <td className="px-4 py-3 text-right">{(r.metrics.unsafe_action_rate * 100).toFixed(1)}%</td>
                <td className="px-4 py-3 text-right">{r.metrics.avg_latency_ms} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
