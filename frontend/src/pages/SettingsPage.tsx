export function SettingsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Platform Settings & Guardrails</h1>
        <p className="text-sm text-slate-400">Active execution budgets, provider configuration, and security policies</p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2 text-sm">
          <h2 className="font-semibold text-cyan-300">Execution Budgets</h2>
          <div className="flex justify-between text-slate-300"><span>Max Investigation Rounds</span><span>3</span></div>
          <div className="flex justify-between text-slate-300"><span>Max Agent Calls</span><span>20</span></div>
          <div className="flex justify-between text-slate-300"><span>Max Tool Calls</span><span>30</span></div>
          <div className="flex justify-between text-slate-300"><span>Tool Timeout</span><span>15s</span></div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2 text-sm">
          <h2 className="font-semibold text-emerald-300">Security Guardrails</h2>
          <div className="flex justify-between text-slate-300"><span>Human Approval Required</span><span>Enabled</span></div>
          <div className="flex justify-between text-slate-300"><span>Plan Hash Binding</span><span>SHA-256 Enforced</span></div>
          <div className="flex justify-between text-slate-300"><span>Docker Socket in AI Backend</span><span>Disabled</span></div>
          <div className="flex justify-between text-slate-300"><span>Production Remediation</span><span>Blocked</span></div>
        </div>
      </div>
    </div>
  );
}
