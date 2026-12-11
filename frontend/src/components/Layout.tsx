import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { useToast } from "../toast";
import { RoleBadge } from "./ui";

export default function Layout() {
  const { me, modules, logout, refresh } = useAuth();
  const toast = useToast();
  const visibleModules = modules.filter((m) => m.allowed.includes("view"));

  if (!me) return null;

  const handleRefresh = async () => {
    await refresh();
    toast.push("Права обновлены с сервера");
  };

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-logo">🛡️</span>
          <div>
            <div className="brand-title">SecureNotes</div>
            <div className="brand-sub">XSS · SQLi · CSRF · RBAC</div>
          </div>
        </div>

        <div className="nav-caption">Модули</div>
        <nav className="nav">
          {visibleModules.map((m) => (
            <NavLink
              key={m.code}
              to={`/${m.code}`}
              className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
            >
              <span className="nav-icon">{m.icon}</span>
              {m.title}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="user-card">
            <div className="avatar">{me.name.charAt(0).toUpperCase()}</div>
            <div className="user-meta">
              <div className="user-name">{me.name}</div>
              <RoleBadge role={me.role} />
            </div>
          </div>
          <div className="footer-actions">
            <button className="btn ghost sm" onClick={handleRefresh} title="Обновить права с сервера">
              ⟳ Права
            </button>
            <button className="btn ghost sm" onClick={() => void logout()}>
              Выйти
            </button>
          </div>
        </div>
      </aside>

      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
