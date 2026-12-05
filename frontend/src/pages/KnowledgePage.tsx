import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Search } from "lucide-react";
import { apiFetch } from "../services/api";

interface KnowledgeHit {
  chunk_id: string;
  title: string;
  source_type: string;
  score: number;
  citation: string;
  content: string;
}

interface KnowledgeDoc {
  id: string;
  title: string;
  source_type: string;
  version: string;
  verified: boolean;
}

export function KnowledgePage() {
  const [query, setQuery] = useState("PostgreSQL connection refused");
  const { data: docs = [] } = useQuery({
    queryKey: ["knowledge-docs"],
    queryFn: () => apiFetch<KnowledgeDoc[]>("/knowledge/documents"),
  });
  const searchMut = useMutation({
    mutationFn: () =>
      apiFetch<KnowledgeHit[]>("/knowledge/search", {
        method: "POST",
        body: JSON.stringify({ query, top_k: 5 }),
      }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Operational Knowledge Base</h1>
        <p className="text-sm text-slate-400">Hybrid RAG (Qdrant + BM25 + RRF) over operational runbooks & verified incidents</p>
      </div>
      <div className="flex gap-3">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="flex-1 px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm"
          placeholder="Search runbooks and historical incidents..."
        />
        <button
          onClick={() => searchMut.mutate()}
          className="px-4 py-2 rounded-lg bg-cyan-500 text-slate-950 font-semibold text-sm flex items-center gap-1.5"
        >
          <Search className="h-4 w-4" /> Search
        </button>
      </div>

      {searchMut.data && (
        <div className="space-y-3">
          {searchMut.data.map((hit) => (
            <div key={hit.chunk_id} className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-1">
              <div className="flex justify-between text-xs text-cyan-400">
                <span>{hit.citation}</span>
                <span>Score: {hit.score}</span>
              </div>
              <pre className="text-xs text-slate-300 whitespace-pre-wrap font-mono mt-2">{hit.content}</pre>
            </div>
          ))}
        </div>
      )}

      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold mb-3">Indexed Documents ({docs.length})</h2>
        <div className="space-y-2 text-xs text-slate-400">
          {docs.map((d) => (
            <div key={d.id} className="flex justify-between border-b border-slate-800 pb-2">
              <span className="text-slate-200">{d.title}</span>
              <span>{d.source_type} • v{d.version}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
