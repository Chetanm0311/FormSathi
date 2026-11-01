import { Navigate, Route, Routes } from "react-router-dom";
import { useAuthStore } from "./store/authStore";

// ── Citizen pages ─────────────────────────────────────────────────────────────
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import ChatPage from "./pages/ChatPage";
import DocumentCenterPage from "./pages/DocumentCenterPage";
import ApplicationWorkspacePage from "./pages/ApplicationWorkspacePage";
import Layout from "./components/Layout/Layout";

// ── Admin pages ───────────────────────────────────────────────────────────────
import AdminLayout from "./components/Layout/AdminLayout";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import AdminApplicationDetailPage from "./pages/AdminApplicationDetailPage";
import AdminAgentPage from "./pages/AdminAgentPage";

// ── Route guards ──────────────────────────────────────────────────────────────

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuthStore();
  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
}

function RequireAdmin({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, role } = useAuthStore();
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (role !== "admin") return <Navigate to="/app" replace />;
  return <>{children}</>;
}

// ── App ───────────────────────────────────────────────────────────────────────

export default function App() {
  return (
    <Routes>
      {/* Public */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />

      {/* Citizen area */}
      <Route
        path="/app"
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="chat" element={<ChatPage />} />
        <Route path="documents" element={<DocumentCenterPage />} />
        <Route path="applications/:id" element={<ApplicationWorkspacePage />} />
      </Route>

      {/* Admin area */}
      <Route
        path="/admin"
        element={
          <RequireAdmin>
            <AdminLayout />
          </RequireAdmin>
        }
      >
        {/* /admin → application queue (pending tab by default) */}
        <Route index element={<AdminDashboardPage />} />
        {/* /admin/applications/:id → single application detail + AI review + decision */}
        <Route path="applications/:id" element={<AdminApplicationDetailPage />} />
        {/* /admin/agent → batch triage + agent explanation */}
        <Route path="agent" element={<AdminAgentPage />} />
      </Route>

      {/* Catch-all */}
      <Route path="*" element={<Navigate to="/" />} />
    </Routes>
  );
}
