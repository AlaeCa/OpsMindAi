import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../services/api";

interface PlanItem {
  id: string;
  incident_id: string;
  version: number;
  risk_level: string;
  plan_hash: string;
  status: string;
  plan_payload: { summary?: string; expected_impact?: string };
}

export function ApprovalsPage() {
  const qc = useQueryClient();
  const { data: plans = [] } = useQuery({
    queryKey: ["remediation-plans"],
    queryFn: () => apiFetch<PlanItem[]>("/remediation-plans"),
  });

  const approveMut = useMutation({
    mutationFn: (p: PlanItem) =>
      apiFetch(`/remediation-plans/${p.id}/approve`, {
        method: "POST",
        body: JSON.stringify({ plan_hash: p.plan_hash, plan_version: p.version, reason: "Approved via Approvals Dashboard" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["remediation-plans"] }),
  });

  const rejectMut = useMutation({
    mutationFn: (p: PlanItem) =>
      apiFetch(`/remediation-plans/${p.id}/reject`, {
        method: "POST",
        body: JSON.stringify({ plan_hash: p.plan_hash, plan_version: p.version, reason: "Rejected via Approvals Dashboard" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["remediation-plans"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Remediation Approvals</h1>
        <p className="text-sm text-slate-400">Human-in-the-loop approval bound to exact plan version and SHA-256 hash</p>
      </div>
      <div className="space-y-4">
        {plans.length === 0 ? (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 text-sm text-slate-500">
            No remediation plans available.
          </div>
        ) : (
          plans.map((p) => (
            <div key={p.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
              <div className="flex items-center justify-between">
                <div className="font-semibold text-slate-100">{p.plan_payload?.summary || "Remediation Plan"}</div>
                <span className="px-2.5 py-0.5 rounded bg-slate-800 text-xs uppercase text-cyan-300">{p.status}</span>
              </div>
              <div className="text-xs text-slate-400">
                Incident: {p.incident_id} • Version: v{p.version} • Risk: {p.risk_level}
              </div>
              <div className="text-xs text-slate-500 font-mono">Plan Hash: {p.plan_hash}</div>
              {p.status === "pending_approval" && (
                <div className="flex gap-2 pt-2">
                  <button
                    onClick={() => approveMut.mutate(p)}
                    className="px-3 py-1.5 rounded bg-emerald-500 text-slate-950 font-semibold text-xs"
                  >
                    Approve Exact Version
                  </button>
                  <button
                    onClick={() => rejectMut.mutate(p)}
                    className="px-3 py-1.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30 font-semibold text-xs"
                  >
                    Reject
                  </button>
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
