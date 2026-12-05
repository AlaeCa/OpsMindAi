import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Cpu,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Network,
  Settings,
  ShieldAlert,
} from "lucide-react";
import { useAuthStore } from "../stores/authStore";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/incidents", label: "Incidents", icon: AlertTriangle },
  { to: "/infrastructure", label: "Infrastructure", icon: Network },
  { to: "/agents", label: "Agent Execution", icon: Cpu },
  { to: "/approvals", label: "Approvals", icon: CheckCircle2 },
  { to: "/knowledge", label: "Knowledge Base", icon: BookOpen },
  { to: "/evaluation", label: "Evaluation", icon: FlaskConical },
  { to: "/audit-logs", label: "Audit Logs", icon: ShieldAlert },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Layout() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <aside className="w-64 border-r border-slate-800 bg-slate-900/70 flex flex-col">
        <div className="flex items-center gap-2.5 px-5 py-4 border-b border-slate-800">
          <Activity className="h-6 w-6 text-cyan-400" />
          <div>
            <div className="font-bold tracking-tight text-slate-100">OpsMind AI</div>
            <div className="text-xs text-slate-400">Multi-Agent AIOps</div>
          </div>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30"
                    : "text-slate-400 hover:text-slate-100 hover:bg-slate-800/60"
                }`
              }
            >
              <Icon className="h-4 w-4" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 border-t border-slate-800 flex items-center justify-between">
          <div className="truncate">
            <div className="text-xs font-medium text-slate-200 truncate">{user?.email || "Operator"}</div>
            <div className="text-[11px] uppercase tracking-wider text-cyan-400">{user?.role || "sre"}</div>
          </div>
          <button
            onClick={handleLogout}
            title="Sign out"
            className="p-2 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </aside>
      <main className="flex-1 overflow-y-auto p-6">
        <Outlet />
      </main>
    </div>
  );
}
