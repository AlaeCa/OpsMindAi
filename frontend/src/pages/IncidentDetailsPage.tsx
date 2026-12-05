import { useEffect } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../services/api";

interface IncidentDetail {
  id: string;
  title: string;
  severity: string;
  status: string;
  summary: string;
  detected_at: string;
  hypotheses: { id: string; description: string; confidence: number }[];
}

interface EvidenceItem {
  id: string;
  source_type: string;
  service: string;
  content: string;
}

interface PlanItem {
  id: string;
  version: number;
  risk_level: string;
  plan_hash: string;
  status: string;
  plan_payload: { summary?: string; expected_impact?: string; actions?: { action_type: string; target_service: string }[] };
}

export function IncidentDetailsPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();

  const { data: incident } = useQuery({
    queryKey: ["incident", id],
    queryFn: () => apiFetch<IncidentDetail>(`/incidents/${id}`),
    enabled: Boolean(id),
  });
  const { data: evidence = [] } = useQuery({
    queryKey: ["incident-evidence", id],
    queryFn: () => apiFetch<EvidenceItem[]>(`/incidents/${id}/evidence`),
    enabled: Boolean(id),
  });
  const { data: plans = [] } = useQuery({
    queryKey: ["incident-plans", id],
    queryFn: () => apiFetch<PlanItem[]>(`/incidents/${id}/remediation-plans`),
    enabled: Boolean(id),
  });

  useEffect(() => {
    if (!id) return;
    const es = new EventSource(`/api/v1/incidents/${id}/events`);
    es.onmessage = () => {
      qc.invalidateQueries({ queryKey: ["incident", id] });
      qc.invalidateQueries({ queryKey: ["incident-evidence", id] });
      qc.invalidateQueries({ queryKey: ["incident-plans", id] });
    };
    return () => es.close();
  }, [id, qc]);

  const approveMut = useMutation({
    mutationFn: (p: PlanItem) =>
      apiFetch(`/remediation-plans/${p.id}/approve`, {
        method: "POST",
        body: JSON.stringify({ plan_hash: p.plan_hash, plan_version: p.version, reason: "Approved in UI" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["incident-plans", id] }),
  });

  if (!incident) return <div className="text-slate-400">Loading incident...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold">{incident.title}</h1>
          <p className="text-xs text-slate-400 mt-1">
            ID: {incident.id} • Detected: {new Date(incident.detected_at).toLocaleString()}
          </p>
        </div>
        <div className="flex gap-2">
          <span className="px-3 py-1 rounded-full bg-amber-500/15 text-amber-300 text-xs uppercase font-semibold">
            {incident.severity}
          </span>
          <span className="px-3 py-1 rounded-full bg-cyan-500/15 text-cyan-300 text-xs uppercase font-semibold">
            {incident.status}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-3">Root Cause Hypotheses</h2>
          {incident.hypotheses.length === 0 ? (
            <p className="text-sm text-slate-500">No hypotheses generated yet.</p>
          ) : (
            <div className="space-y-3">
              {incident.hypotheses.map((h) => (
                <div key={h.id} className="p-3 rounded-lg bg-slate-950 border border-slate-800">
                  <div className="text-sm font-medium text-slate-100">{h.description}</div>
                  <div className="text-xs text-cyan-400 mt-1">Confidence: {(h.confidence * 100).toFixed(0)}%</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-200 mb-3">Remediation Plans & Approvals</h2>
          {plans.length === 0 ? (
            <p className="text-sm text-slate-500">No remediation plans proposed yet.</p>
          ) : (
            <div className="space-y-3">
              {plans.map((p) => (
                <div key={p.id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-300 font-semibold">v{p.version} • Risk: {p.risk_level}</span>
                    <span className="text-cyan-400 uppercase">{p.status}</span>
                  </div>
                  <div className="text-sm text-slate-200">{p.plan_payload?.summary}</div>
                  <div className="text-xs text-slate-500 font-mono truncate">Hash: {p.plan_hash}</div>
                  {p.status === "pending_approval" && (
                    <button
                      onClick={() => approveMut.mutate(p)}
                      className="px-3 py-1.5 rounded bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-xs"
                    >
                      Approve Exact Version
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3">Collected Evidence ({evidence.length})</h2>
        <div className="space-y-2">
          {evidence.map((ev) => (
            <div key={ev.id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs">
              <div className="text-cyan-400 font-semibold mb-1">
                [{ev.source_type}] {ev.service}
              </div>
              <pre className="whitespace-pre-wrap text-slate-300 font-mono">{ev.content}</pre>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
