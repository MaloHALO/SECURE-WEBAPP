import { Fragment, useCallback, useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { useToast } from "../toast";
import { EmptyState, Modal, PageHeader, RoleBadge } from "../components/ui";
import type { AdminUser, RoleFull } from "../types";

type Tab = "users" | "matrix";

const fmtTime = (s: string) =>
  new Date(s).toLocaleString("ru-RU", {
    day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
  });

function CreateUserModal({
  roles, onClose, onSaved,
}: {
  roles: RoleFull[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const toast = useToast();
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [roleCode, setRoleCode] = useState("user");
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api("/access/users/", {
        method: "POST",
        body: {
          username,
          display_name: displayName,
          password: password || undefined,
          role_code: roleCode,
        },
      });
      toast.push("Пользователь создан (пароль захеширован PBKDF2)");
      onSaved();
      onClose();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Ошибка", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title="Новый пользователь" onClose={onClose}>
      <form onSubmit={submit}>
        <div className="field">
          <label>Логин</label>
          <input value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus />
        </div>
        <div className="field">
          <label>Имя</label>
          <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
        </div>
        <div className="field">
          <label>Пароль</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="мин. 8 символов, не только цифры"
          />
        </div>
        <div className="field">
          <label>Роль</label>
          <select value={roleCode} onChange={(e) => setRoleCode(e.target.value)}>
            {roles.map((r) => (
              <option key={r.code} value={r.code}>{r.name}</option>
            ))}
          </select>
        </div>
        <div className="form-actions">
          <button type="button" className="btn light" onClick={onClose}>Отмена</button>
          <button className="btn" disabled={busy || !username.trim()}>
            {busy ? "Создание…" : "Создать"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function UsersTab() {
  const { me, can } = useAuth();
  const toast = useToast();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [roles, setRoles] = useState<RoleFull[]>([]);
  const [creating, setCreating] = useState(false);
  const [loading, setLoading] = useState(true);

  const fail = (e: unknown) =>
    toast.push(e instanceof Error ? e.message : "Ошибка", "error");

  const load = useCallback(async () => {
    try {
      const [userList, roleList] = await Promise.all([
        api<AdminUser[]>("/access/users/"),
        api<RoleFull[]>("/access/roles/"),
      ]);
      setUsers(userList);
      setRoles(roleList);
    } catch (e) {
      fail(e);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const changeRole = async (user: AdminUser, roleCode: string) => {
    try {
      const updated = await api<AdminUser>(`/access/users/${user.id}/`, {
        method: "PATCH",
        body: { role_code: roleCode },
      });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      toast.push(`Роль пользователя ${user.username} изменена`);
    } catch (e) {
      fail(e);
      void load();
    }
  };

  const remove = async (user: AdminUser) => {
    if (!window.confirm(`Удалить пользователя ${user.username}?`)) return;
    try {
      await api(`/access/users/${user.id}/`, { method: "DELETE" });
      toast.push("Пользователь удалён");
      void load();
    } catch (e) {
      fail(e);
    }
  };

  return (
    <div className="panel">
      <div className="toolbar">
        <span className="toolbar-title">Учётные записи · {users.length}</span>
        {can("access", "create") && (
          <button className="btn" onClick={() => setCreating(true)}>＋ Пользователь</button>
        )}
      </div>
      {loading ? (
        <EmptyState text="Загрузка…" />
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Пользователь</th>
              <th>Роль</th>
              <th>Создан</th>
              <th style={{ textAlign: "right" }}>Действия</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => {
              const self = u.id === me?.id;
              return (
                <tr key={u.id}>
                  <td>
                    <b>{u.display_name || u.username}</b>
                    <div className="subcell">@{u.username}{self ? " · это вы" : ""}</div>
                  </td>
                  <td>
                    {can("access", "edit") && !self ? (
                      <select
                        className="inline-select"
                        value={u.role_code ?? ""}
                        onChange={(e) => void changeRole(u, e.target.value)}
                      >
                        {roles.map((r) => (
                          <option key={r.code} value={r.code}>{r.name}</option>
                        ))}
                      </select>
                    ) : (
                      <RoleBadge role={u.role_code
                        ? { code: u.role_code, name: u.role_name, color: u.role_color }
                        : null} />
                    )}
                  </td>
                  <td className="muted">{fmtTime(u.date_joined)}</td>
                  <td>
                    <div className="row-actions">
                      {can("access", "delete") && (
                        <button
                          className="icon-btn danger"
                          disabled={self}
                          title={self ? "Нельзя удалить себя" : "Удалить"}
                          onClick={() => void remove(u)}
                        >
                          🗑️
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {creating && (
        <CreateUserModal roles={roles} onClose={() => setCreating(false)} onSaved={() => void load()} />
      )}
    </div>
  );
}

function MatrixTab() {
  const { modules } = useAuth();
  const toast = useToast();
  const [roles, setRoles] = useState<RoleFull[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setRoles(await api<RoleFull[]>("/access/roles/"));
      } catch (e) {
        toast.push(e instanceof Error ? e.message : "Ошибка", "error");
      } finally {
        setLoading(false);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (loading) return <div className="panel"><EmptyState text="Загрузка…" /></div>;

  return (
    <div className="panel">
      <div className="toolbar">
        <span className="toolbar-title">Матрица прав: роли × модули × действия</span>
      </div>
      <div className="matrix-wrap">
        <table className="matrix">
          <thead>
            <tr>
              <th>Модуль / право</th>
              {roles.map((r) => (
                <th key={r.id}>
                  <div className="role-head">
                    <RoleBadge role={{ code: r.code, name: r.name, color: r.color }} />
                    <small>{r.users_count} польз. · {r.edit_scope === "all" ? "все объекты" : "только свои"}</small>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {modules.map((m) => (
              <Fragment key={m.code}>
                <tr className="module-row">
                  <td colSpan={roles.length + 1}>{m.icon} {m.title}</td>
                </tr>
                {Object.entries(m.actions).map(([action, label]) => {
                  const code = `${m.code}.${action}`;
                  return (
                    <tr key={code}>
                      <td>
                        <span className="perm-label">{label}</span>
                        <span className="perm-code">{code}</span>
                      </td>
                      {roles.map((r) => (
                        <td key={r.id}>
                          <input
                            type="checkbox"
                            checked={r.permissions.includes(code)}
                            disabled
                            title={code}
                          />
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      <div className="matrix-note">
        Матрица доступна только для просмотра. Права проверяются сервером при каждом
        запросе; отказы фиксируются в журнале безопасности (вкладка «Журнал» на полигоне).
      </div>
    </div>
  );
}

export default function Access() {
  const [tab, setTab] = useState<Tab>("users");

  return (
    <div className="page">
      <PageHeader code="access" />
      <div className="tabs">
        <button className={`tab${tab === "users" ? " active" : ""}`} onClick={() => setTab("users")}>
          👥 Пользователи
        </button>
        <button className={`tab${tab === "matrix" ? " active" : ""}`} onClick={() => setTab("matrix")}>
          🧮 Матрица прав
        </button>
      </div>
      {tab === "users" && <UsersTab />}
      {tab === "matrix" && <MatrixTab />}
    </div>
  );
}
