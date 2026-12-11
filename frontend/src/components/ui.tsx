import { useEffect, type ReactNode } from "react";
import { useAuth } from "../auth";
import type { RoleBrief } from "../types";

export function Badge({ color, children }: { color: string; children: ReactNode }) {
  return (
    <span
      className="badge"
      style={{ background: `${color}1a`, color, borderColor: `${color}55` }}
    >
      {children}
    </span>
  );
}

export function RoleBadge({ role }: { role: RoleBrief | null }) {
  if (!role) return <Badge color="#64748b">Без роли</Badge>;
  return <Badge color={role.color}>{role.name}</Badge>;
}

/** Заголовок страницы модуля + чипы «что разрешено моей роли». */
export function PageHeader({ code }: { code: string }) {
  const { modules } = useAuth();
  const module = modules.find((m) => m.code === code);
  if (!module) return null;
  return (
    <header className="page-head">
      <div>
        <h1>
          <span className="page-icon">{module.icon}</span> {module.title}
        </h1>
        <p className="muted">{module.description}</p>
      </div>
      <div className="chips" title="Действия, разрешённые вашей роли в этом модуле">
        <span className="chips-label">Ваши права:</span>
        {module.allowed.map((action) => (
          <span key={action} className="chip">
            {module.actions[action] ?? action}
          </span>
        ))}
      </div>
    </header>
  );
}

export function Modal({
  title, onClose, children, width = 560,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  width?: number;
}) {
  useEffect(() => {
    const handler = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onClose]);

  return (
    <div
      className="overlay"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="modal" style={{ maxWidth: width }}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="icon-btn" onClick={onClose} title="Закрыть">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function EmptyState({ text }: { text: string }) {
  return <div className="empty">{text}</div>;
}
