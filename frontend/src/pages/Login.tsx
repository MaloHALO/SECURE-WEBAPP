import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../auth";

const DEMO_ACCOUNTS = [
  { username: "admin", password: "admin123", role: "Администратор", color: "#dc2626", hint: "полный доступ + журнал" },
  { username: "moderator", password: "moderator123", role: "Модератор", color: "#d97706", hint: "модерация всего контента" },
  { username: "user", password: "user123", role: "Пользователь", color: "#2563eb", hint: "только свои объекты" },
  { username: "viewer", password: "viewer123", role: "Наблюдатель", color: "#64748b", hint: "только чтение" },
];

export default function Login() {
  const { me, login, loading } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!loading && me) return <Navigate to="/" replace />;

  const doLogin = async (u: string, p: string) => {
    setBusy(true);
    setError("");
    try {
      await login(u, p);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка входа");
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void doLogin(username, password);
  };

  return (
    <div className="login-wrap">
      <div className="login-card">
        <div className="login-brand">🛡️</div>
        <h1>SecureNotes</h1>
        <p className="muted center">
          Веб-приложение с защитой от XSS, SQL-инъекций и CSRF
          и разграничением прав доступа
        </p>

        <form onSubmit={submit} className="login-form">
          <div className="field">
            <label>Логин</label>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="например, user"
              autoFocus
            />
          </div>
          <div className="field">
            <label>Пароль</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          {error && <div className="form-error">{error}</div>}
          <button className="btn wide" disabled={busy || !username || !password}>
            {busy ? "Входим…" : "Войти"}
          </button>
        </form>

        <div className="demo-caption">Демо-вход в один клик</div>
        <div className="demo-grid">
          {DEMO_ACCOUNTS.map((acc) => (
            <button
              key={acc.username}
              className="demo-btn"
              disabled={busy}
              onClick={() => void doLogin(acc.username, acc.password)}
            >
              <span className="demo-dot" style={{ background: acc.color }} />
              <span className="demo-text">
                <b>{acc.role}</b>
                <small>{acc.hint}</small>
              </span>
            </button>
          ))}
        </div>
        <p className="login-note">
          Вход защищён CSRF-токеном и лимитом попыток (5 за минуту).
          Пароли демо-учётных записей: <code>логин + 123</code>
        </p>
      </div>
    </div>
  );
}
