import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../services/api";

interface AuditEntry {
  id: string;
  user_id: string | null;
  event_type: string;
  resource_type: string;
  resource_id: string;
  timestamp: string;
}

export function AuditLogsPage() {
  const { data: logs = [] } = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => apiFetch<AuditEntry[]>("/auth/audit-logs"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Audit Logs</h1>
        <p className="text-sm text-slate-400">Immutable record of authentication, approvals, and remediation actions</p>
      </div>
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-950/60 text-slate-400 text-xs uppercase">
            <tr>
              <th className="text-left px-4 py-3">Timestamp</th>
              <th className="text-left px-4 py-3">Event</th>
              <th className="text-left px-4 py-3">Resource</th>
              <th className="text-left px-4 py-3">Actor ID</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {logs.map((l) => (
              <tr key={l.id}>
                <td className="px-4 py-2.5 text-xs text-slate-400">{new Date(l.timestamp).toLocaleString()}</td>
                <td className="px-4 py-2.5 font-mono text-xs text-cyan-300">{l.event_type}</td>
                <td className="px-4 py-2.5 text-xs">{l.resource_type}:{l.resource_id}</td>
                <td className="px-4 py-2.5 text-xs text-slate-400 font-mono">{l.user_id || "system"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
