import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import { ToastProvider } from "./toast";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Notes from "./pages/Notes";
import Lab from "./pages/Lab";
import Access from "./pages/Access";

function Splash() {
  return (
    <div className="splash">
      <div className="spinner" />
      Загрузка…
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { me, loading } = useAuth();
  if (loading) return <Splash />;
  if (!me) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function ModuleGuard({ code, children }: { code: string; children: ReactNode }) {
  const { can, me } = useAuth();
  if (!can(code, "view")) {
    return (
      <div className="page">
        <div className="panel denied">
          <div className="denied-icon">🔒</div>
          <h2>Доступ запрещён</h2>
          <p>
            Роль {me?.role ? `«${me.role.name}»` : ""} не имеет права{" "}
            <code>{code}.view</code>. Попытка будет зафиксирована сервером при
            обращении к API.
          </p>
        </div>
      </div>
    );
  }
  return <>{children}</>;
}

function Home() {
  const { modules } = useAuth();
  const first = modules.find((m) => m.allowed.includes("view"));
  if (!first) {
    return (
      <div className="page">
        <div className="panel denied">
          <div className="denied-icon">🗂️</div>
          <h2>Нет доступных модулей</h2>
          <p>Вашей роли не назначено ни одного права на просмотр.</p>
        </div>
      </div>
    );
  }
  return <Navigate to={`/${first.code}`} replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route
              element={
                <RequireAuth>
                  <Layout />
                </RequireAuth>
              }
            >
              <Route index element={<Home />} />
              <Route
                path="/notes"
                element={
                  <ModuleGuard code="notes">
                    <Notes />
                  </ModuleGuard>
                }
              />
              <Route
                path="/lab"
                element={
                  <ModuleGuard code="lab">
                    <Lab />
                  </ModuleGuard>
                }
              />
              <Route
                path="/access"
                element={
                  <ModuleGuard code="access">
                    <Access />
                  </ModuleGuard>
                }
              />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
