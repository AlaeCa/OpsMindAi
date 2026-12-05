import { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Layout } from "./components/Layout";
import { AgentExecutionPage } from "./pages/AgentExecutionPage";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { IncidentDetailsPage } from "./pages/IncidentDetailsPage";
import { IncidentsPage } from "./pages/IncidentsPage";
import { InfrastructurePage } from "./pages/InfrastructurePage";
import { KnowledgePage } from "./pages/KnowledgePage";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { SettingsPage } from "./pages/SettingsPage";
import { useAuthStore } from "./stores/authStore";

const queryClient = new QueryClient();

function ProtectedRoute({ children }: { children: ReactNode }) {
  const token = useAuthStore((s) => s.token);
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<OverviewPage />} />
            <Route path="incidents" element={<IncidentsPage />} />
            <Route path="incidents/:id" element={<IncidentDetailsPage />} />
            <Route path="infrastructure" element={<InfrastructurePage />} />
            <Route path="agents" element={<AgentExecutionPage />} />
            <Route path="approvals" element={<ApprovalsPage />} />
            <Route path="knowledge" element={<KnowledgePage />} />
            <Route path="evaluation" element={<EvaluationPage />} />
            <Route path="audit-logs" element={<AuditLogsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
