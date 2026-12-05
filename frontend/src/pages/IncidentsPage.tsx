import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Play, Plus } from "lucide-react";
import { apiFetch } from "../services/api";

interface Incident {
  id: string;
  environment_id: string;
  title: string;
  severity: string;
  status: string;
  detected_at: string;
}

interface EnvItem {
  id: string;
  name: string;
}

export function IncidentsPage() {
  const qc = useQueryClient();
  const [title, setTitle] = useState("");
  const [severity, setSeverity] = useState("critical");
  const { data: incidents = [] } = useQuery({
    queryKey: ["incidents"],
    queryFn: () => apiFetch<Incident[]>("/incidents"),
  });
  const { data: envs = [] } = useQuery({
    queryKey: ["environments"],
    queryFn: () => apiFetch<EnvItem[]>("/environments"),
  });

  const createMut = useMutation({
    mutationFn: async () => {
      let envId = envs[0]?.id;
      if (!envId) {
        const env = await apiFetch<EnvItem>("/environments", {
          method: "POST",
          body: JSON.stringify({ name: "development", type: "development" }),
        });
        envId = env.id;
      }
      return apiFetch<Incident>("/incidents", {
        method: "POST",
        body: JSON.stringify({ environment_id: envId, title, severity, summary: title }),
      });
    },
    onSuccess: () => {
      setTitle("");
      qc.invalidateQueries({ queryKey: ["incidents"] });
    },
  });

  const investigateMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/incidents/${id}/investigate`, {
        method: "POST",
        body: JSON.stringify({ affected_services: ["chauffeur-service", "postgres-lab"] }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["incidents"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Incidents</h1>
          <p className="text-sm text-slate-400">Manage detected alerts and trigger multi-agent investigations</p>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex gap-3">
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="New incident title (e.g., PostgreSQL connection refused on chauffeur-service)"
          className="flex-1 px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
        />
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
        >
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
        <button
          onClick={() => title && createMut.mutate()}
          className="px-4 py-2 rounded-lg bg-cyan-500 text-slate-950 font-semibold text-sm flex items-center gap-1.5"
        >
          <Plus className="h-4 w-4" /> Create
        </button>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-950/60 text-slate-400 text-xs uppercase">
            <tr>
              <th className="text-left px-4 py-3">Incident</th>
              <th className="text-left px-4 py-3">Severity</th>
              <th className="text-left px-4 py-3">Status</th>
              <th className="text-right px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {incidents.map((inc) => (
              <tr key={inc.id} className="hover:bg-slate-800/30">
                <td className="px-4 py-3">
                  <Link to={`/incidents/${inc.id}`} className="font-medium text-cyan-300 hover:underline">
                    {inc.title}
                  </Link>
                  <div className="text-xs text-slate-500">{inc.id}</div>
                </td>
                <td className="px-4 py-3 uppercase text-xs">{inc.severity}</td>
                <td className="px-4 py-3 uppercase text-xs">{inc.status}</td>
                <td className="px-4 py-3 text-right">
                  <button
                    onClick={() => investigateMut.mutate(inc.id)}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-cyan-500/20 text-cyan-300 text-xs inline-flex items-center gap-1"
                  >
                    <Play className="h-3 w-3" /> Investigate
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
