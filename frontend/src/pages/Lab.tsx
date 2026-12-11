import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { useToast } from "../toast";
import { Badge, EmptyState, PageHeader } from "../components/ui";
import type {
  BruteResult, EventKind, Protection, SecurityEvent, SqliResult, XssResult,
} from "../types";

type Tab = "poly" | "measures" | "journal";

const KIND_META: Record<EventKind, { label: string; color: string }> = {
  xss: { label: "XSS", color: "#9333ea" },
  sqli: { label: "SQL-инъекция", color: "#0891b2" },
  csrf: { label: "CSRF", color: "#d97706" },
  bruteforce: { label: "Подбор пароля", color: "#dc2626" },
  authz: { label: "Отказ доступа", color: "#64748b" },
  auth: { label: "Аутентификация", color: "#16a34a" },
};

const fmtTime = (s: string) =>
  new Date(s).toLocaleString("ru-RU", {
    day: "2-digit", month: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  });

/* ── Карточка 1: XSS ───────────────────────────────── */

function XssCard() {
  const toast = useToast();
  const [payload, setPayload] = useState(
    '<script>alert("XSS")</script><img src=x onerror=alert(1)>Привет!',
  );
  const [result, setResult] = useState<XssResult | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true);
    try {
      setResult(await api<XssResult>("/lab/xss/", { method: "POST", body: { payload } }));
    } catch (e) {
      toast.push(e instanceof Error ? e.message : "Ошибка", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel probe-card">
      <div className="probe-head">
        <span className="probe-icon">🧼</span>
        <h3>Хранимый XSS</h3>
      </div>
      <p className="probe-desc">
        Внедрение скрипта в комментарий. Сервер вычищает HTML, React экранирует
        вывод, CSP запрещает inline-скрипты.
      </p>
      <textarea value={payload} onChange={(e) => setPayload(e.target.value)} />
      <div className="probe-actions">
        <button className="btn danger" onClick={() => void run()} disabled={busy || !payload}>
          {busy ? "Атака…" : "⚔️ Внедрить скрипт"}
        </button>
      </div>
      {result && (
        <div className="probe-result">
          {result.detected ? (
            <span className="status-chip ok">✓ Атака отражена: {result.detected}</span>
          ) : (
            <span className="status-chip warn">HTML не обнаружен (контрольный ввод)</span>
          )}
          <div className="code-label">Отправлено</div>
          <div className="code-block">{result.original}</div>
          <div className="code-label">Что попало бы в БД</div>
          <div className="code-block">{result.stored || "(пусто — весь ввод был HTML)"}</div>
          <p className="probe-explanation">{result.explanation}</p>
        </div>
      )}
    </div>
  );
}

/* ── Карточка 2: SQL-инъекция ──────────────────────── */

function SqliCard() {
  const toast = useToast();
  const [payload, setPayload] = useState("' OR '1'='1' --");
  const [result, setResult] = useState<SqliResult | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true);
    try {
      setResult(await api<SqliResult>("/lab/sqli/", { method: "POST", body: { payload } }));
    } catch (e) {
      toast.push(e instanceof Error ? e.message : "Ошибка", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel probe-card">
      <div className="probe-head">
        <span className="probe-icon">🗄️</span>
        <h3>SQL-инъекция</h3>
      </div>
      <p className="probe-desc">
        Попытка изменить SQL-запрос поиска. ORM передаёт ввод только как
        параметр — структура запроса неприкосновенна.
      </p>
      <input type="text" value={payload} onChange={(e) => setPayload(e.target.value)} />
      <div className="probe-actions">
        <button className="btn danger" onClick={() => void run()} disabled={busy || !payload}>
          {busy ? "Атака…" : "⚔️ Инъекция в поиск"}
        </button>
        <button
          className="btn light"
          onClick={() => setPayload("'; DROP TABLE notes_note; --")}
        >
          вариант с DROP TABLE
        </button>
      </div>
      {result && (
        <div className="probe-result">
          {result.detected ? (
            <span className="status-chip ok">✓ Инъекция распознана: {result.detected}</span>
          ) : (
            <span className="status-chip warn">Сигнатура не найдена (контрольный ввод)</span>
          )}
          <div className="code-label">Выполненный SQL</div>
          <div className="code-block">{result.sql}</div>
          <p className="probe-explanation">
            Совпадений: <b>{result.matches}</b>. {result.explanation}
          </p>
        </div>
      )}
    </div>
  );
}

/* ── Карточка 3: CSRF ──────────────────────────────── */

function CsrfCard() {
  const [without, setWithout] = useState<string | null>(null);
  const [withToken, setWithToken] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const attack = async () => {
    setBusy(true);
    setWithout(null);
    try {
      // Имитация запроса со стороннего сайта: cookie уйдут, но заголовка нет
      await api("/lab/csrf-probe/", { method: "POST", body: {}, omitCsrf: true });
      setWithout("unexpected-200");
    } catch (e) {
      if (e instanceof ApiError) setWithout(`${e.status}: ${e.message}`);
      else setWithout("Ошибка сети");
    } finally {
      setBusy(false);
    }
  };

  const legitimate = async () => {
    setBusy(true);
    setWithToken(null);
    try {
      await api<{ ok: boolean }>("/lab/csrf-probe/", { method: "POST", body: {} });
      setWithToken("200: запрос с корректным X-CSRFToken принят");
    } catch (e) {
      setWithToken(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel probe-card">
      <div className="probe-head">
        <span className="probe-icon">🎫</span>
        <h3>CSRF</h3>
      </div>
      <p className="probe-desc">
        Подделка запроса от имени пользователя. Браузер отправляет cookie, но
        сторонний сайт не знает значение csrftoken — сервер отклоняет запрос.
      </p>
      <div className="probe-actions">
        <button className="btn danger" onClick={() => void attack()} disabled={busy}>
          ⚔️ Запрос без токена
        </button>
        <button className="btn light" onClick={() => void legitimate()} disabled={busy}>
          Запрос с токеном
        </button>
      </div>
      {(without || withToken) && (
        <div className="probe-result">
          {without && (
            <>
              <div className="code-label">Атакующий запрос (без X-CSRFToken)</div>
              <span className="status-chip ok">✓ Отклонён сервером</span>
              <div className="code-block">{without}</div>
            </>
          )}
          {withToken && (
            <>
              <div className="code-label">Легитимный запрос (с X-CSRFToken)</div>
              <div className="code-block">{withToken}</div>
            </>
          )}
          <p className="probe-explanation">
            Событие отклонённого запроса записано в журнал безопасности как CSRF-атака.
          </p>
        </div>
      )}
    </div>
  );
}

/* ── Карточка 4: подбор пароля ─────────────────────── */

function BruteCard() {
  const toast = useToast();
  const [result, setResult] = useState<BruteResult | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true);
    try {
      setResult(await api<BruteResult>("/lab/bruteforce/", {
        method: "POST", body: { username: "admin" },
      }));
    } catch (e) {
      toast.push(e instanceof Error ? e.message : "Ошибка", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel probe-card">
      <div className="probe-head">
        <span className="probe-icon">🔑</span>
        <h3>Подбор пароля</h3>
      </div>
      <p className="probe-desc">
        Серия попыток входа. После 5 попыток за 60 секунд включается лимит
        (HTTP 429). Пароли хранятся как PBKDF2-хеши.
      </p>
      <div className="probe-actions">
        <button className="btn danger" onClick={() => void run()} disabled={busy}>
          {busy ? "Подбор…" : "⚔️ 7 попыток входа"}
        </button>
      </div>
      {result && (
        <div className="probe-result">
          <span className="status-chip ok">✓ Лимит сработал ({result.limit})</span>
          <div className="attempts">
            {result.attempts.map((a) => (
              <span key={a.n} className={`attempt${a.status === 429 ? " limited" : ""}`}>
                #{a.n} → {a.status}
              </span>
            ))}
          </div>
          <p className="probe-explanation">{result.explanation}</p>
        </div>
      )}
    </div>
  );
}

/* ── Вкладка «Меры защиты» ─────────────────────────── */

function MeasuresTab() {
  const toast = useToast();
  const [items, setItems] = useState<Protection[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setItems(await api<Protection[]>("/lab/protections/"));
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
    <>
      {items.map((p) => (
        <div className="panel protection-card" key={p.code}>
          <h3>{p.icon} {p.title}</h3>
          <p className="muted" style={{ margin: 0 }}>{p.summary}</p>
          <ul>
            {p.points.map((point, i) => <li key={i}>{point}</li>)}
          </ul>
        </div>
      ))}
    </>
  );
}

/* ── Вкладка «Журнал безопасности» ─────────────────── */

function JournalTab() {
  const toast = useToast();
  const [events, setEvents] = useState<SecurityEvent[]>([]);
  const [kind, setKind] = useState<string>("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (filter: string) => {
    setLoading(true);
    try {
      const path = filter ? `/access/events/?kind=${filter}` : "/access/events/";
      setEvents(await api<SecurityEvent[]>(path));
    } catch (e) {
      toast.push(e instanceof Error ? e.message : "Ошибка", "error");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    void load(kind);
  }, [kind, load]);

  const verdict = (e: SecurityEvent) => {
    if (!e.blocked) return <span className="verdict-ok">{e.kind === "auth" ? "успешно" : "зафиксировано"}</span>;
    if (e.kind === "authz") return <span className="verdict-denied">доступ запрещён</span>;
    if (e.kind === "auth") return <span className="verdict-denied">вход отклонён</span>;
    return <span className="verdict-ok">атака отражена</span>;
  };

  return (
    <div className="panel">
      <div className="toolbar" style={{ flexWrap: "wrap" }}>
        <span className="toolbar-title">События безопасности · {events.length}</span>
        <div style={{ display: "flex", gap: 8 }}>
          <select className="inline-select" value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">Все типы</option>
            {Object.entries(KIND_META).map(([code, meta]) => (
              <option key={code} value={code}>{meta.label}</option>
            ))}
          </select>
          <button className="btn light sm" onClick={() => void load(kind)}>⟳ Обновить</button>
        </div>
      </div>
      {loading ? (
        <EmptyState text="Загрузка…" />
      ) : events.length === 0 ? (
        <EmptyState text="Событий пока нет — запустите атаку на полигоне" />
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Время</th>
              <th>Пользователь</th>
              <th>Тип</th>
              <th>Полезная нагрузка</th>
              <th>Детали</th>
              <th>Результат</th>
            </tr>
          </thead>
          <tbody>
            {events.map((e) => (
              <tr key={e.id}>
                <td className="muted">{fmtTime(e.created_at)}</td>
                <td>{e.username || "—"}</td>
                <td><Badge color={KIND_META[e.kind].color}>{KIND_META[e.kind].label}</Badge></td>
                <td>{e.payload ? <span className="payload-cell" title={e.payload}>{e.payload}</span> : "—"}</td>
                <td className="subcell">{e.details}</td>
                <td>{verdict(e)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/* ── Страница модуля ───────────────────────────────── */

export default function Lab() {
  const { can } = useAuth();
  const [tab, setTab] = useState<Tab>("poly");
  const showJournal = can("access", "view");

  return (
    <div className="page">
      <PageHeader code="lab" />
      <div className="tabs">
        <button className={`tab${tab === "poly" ? " active" : ""}`} onClick={() => setTab("poly")}>
          ⚔️ Полигон атак
        </button>
        <button className={`tab${tab === "measures" ? " active" : ""}`} onClick={() => setTab("measures")}>
          🧱 Меры защиты
        </button>
        {showJournal && (
          <button className={`tab${tab === "journal" ? " active" : ""}`} onClick={() => setTab("journal")}>
            📋 Журнал безопасности
          </button>
        )}
      </div>

      {tab === "poly" && (
        <div className="lab-grid">
          <XssCard />
          <SqliCard />
          <CsrfCard />
          <BruteCard />
        </div>
      )}
      {tab === "measures" && <MeasuresTab />}
      {tab === "journal" && showJournal && <JournalTab />}
    </div>
  );
}
