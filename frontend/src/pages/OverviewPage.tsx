import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Clock, Server } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "../services/api";

interface Stats {
  total_incidents: number;
  open_incidents: number;
  pending_approvals: number;
  healthy_services: number;
}

interface IncidentItem {
  id: string;
  title: string;
  severity: string;
  status: string;
  detected_at: string;
}

const SERIES_DATA = [
  { time: "T-30m", errorRate: 1.0, incidents: 0 },
  { time: "T-20m", errorRate: 1.2, incidents: 0 },
  { time: "T-10m", errorRate: 18.5, incidents: 1 },
  { time: "T-5m", errorRate: 42.0, incidents: 2 },
  { time: "Now", errorRate: 4.5, incidents: 1 },
];

export function OverviewPage() {
  const { data: stats } = useQuery({
    queryKey: ["statistics"],
    queryFn: () => apiFetch<Stats>("/statistics"),
  });
  const { data: incidents = [] } = useQuery({
    queryKey: ["incidents"],
    queryFn: () => apiFetch<IncidentItem[]>("/incidents?limit=10"),
  });

  const kpis = [
    { label: "Open Incidents", value: stats?.open_incidents ?? 0, icon: AlertTriangle, color: "text-amber-400" },
    { label: "Healthy Services", value: stats?.healthy_services ?? 0, icon: Server, color: "text-emerald-400" },
    { label: "Pending Approvals", value: stats?.pending_approvals ?? 0, icon: Clock, color: "text-cyan-400" },
    { label: "Total Incidents", value: stats?.total_incidents ?? 0, icon: CheckCircle2, color: "text-slate-300" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Infrastructure Overview</h1>
        <p className="text-sm text-slate-400">Real-time AIOps incident telemetry & multi-agent status</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {kpis.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-slate-400">{label}</div>
              <div className="text-2xl font-bold mt-1">{value}</div>
            </div>
            <Icon className={`h-7 w-7 ${color}`} />
          </div>
        ))}
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-4">Lab HTTP 5xx Error Rate (%)</h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={SERIES_DATA}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="time" stroke="#94a3b8" fontSize={12} />
              <YAxis stroke="#94a3b8" fontSize={12} />
              <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
              <Area type="monotone" dataKey="errorRate" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.15} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-200 mb-3">Recent Incidents</h2>
        <div className="divide-y divide-slate-800">
          {incidents.length === 0 ? (
            <p className="text-sm text-slate-500 py-4">No incidents recorded yet.</p>
          ) : (
            incidents.map((inc) => (
              <Link
                key={inc.id}
                to={`/incidents/${inc.id}`}
                className="flex items-center justify-between py-3 hover:bg-slate-800/40 px-2 rounded-lg"
              >
                <div>
                  <div className="text-sm font-medium text-slate-100">{inc.title}</div>
                  <div className="text-xs text-slate-500">{new Date(inc.detected_at).toLocaleString()}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 text-xs rounded bg-amber-500/15 text-amber-300 uppercase">
                    {inc.severity}
                  </span>
                  <span className="px-2 py-0.5 text-xs rounded bg-slate-800 text-slate-300 uppercase">
                    {inc.status}
                  </span>
                </div>
              </Link>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
