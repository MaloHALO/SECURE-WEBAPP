import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { useToast } from "../toast";
import { EmptyState, Modal, PageHeader } from "../components/ui";
import type { Comment, Note } from "../types";

const fmtDate = (s: string) =>
  new Date(s).toLocaleString("ru-RU", {
    day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
  });

function NoteForm({
  note, onClose, onSaved,
}: {
  note?: Note;
  onClose: () => void;
  onSaved: () => void;
}) {
  const toast = useToast();
  const [title, setTitle] = useState(note?.title ?? "");
  const [body, setBody] = useState(note?.body ?? "");
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (note) {
        await api(`/notes/${note.id}/`, { method: "PATCH", body: { title, body } });
        toast.push("Заметка обновлена");
      } else {
        await api("/notes/", { method: "POST", body: { title, body } });
        toast.push("Заметка создана");
      }
      onSaved();
      onClose();
    } catch (err) {
      toast.push(err instanceof Error ? err.message : "Ошибка", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={note ? "Редактирование заметки" : "Новая заметка"} onClose={onClose}>
      <form onSubmit={submit}>
        <div className="field">
          <label>Заголовок</label>
          <input value={title} onChange={(e) => setTitle(e.target.value)} required autoFocus />
        </div>
        <div className="field">
          <label>Текст</label>
          <textarea value={body} onChange={(e) => setBody(e.target.value)} />
        </div>
        <p className="muted" style={{ fontSize: 12 }}>
          🧼 Любой HTML в тексте будет удалён сервером (защита от хранимого XSS).
        </p>
        <div className="form-actions">
          <button type="button" className="btn light" onClick={onClose}>Отмена</button>
          <button className="btn" disabled={busy || !title.trim()}>
            {busy ? "Сохранение…" : "Сохранить"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export default function Notes() {
  const { me, can } = useAuth();
  const toast = useToast();
  const [notes, setNotes] = useState<Note[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [activeSearch, setActiveSearch] = useState("");
  const [expanded, setExpanded] = useState<number | null>(null);
  const [comments, setComments] = useState<Comment[]>([]);
  const [commentBody, setCommentBody] = useState("");
  const [editing, setEditing] = useState<Note | null>(null);
  const [creating, setCreating] = useState(false);

  const fail = (e: unknown) =>
    toast.push(e instanceof Error ? e.message : "Ошибка", "error");

  const load = useCallback(async (query = "") => {
    setLoading(true);
    try {
      const path = query ? `/notes/?search=${encodeURIComponent(query)}` : "/notes/";
      setNotes(await api<Note[]>(path));
      setActiveSearch(query);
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

  const loadComments = async (noteId: number) => {
    try {
      setComments(await api<Comment[]>(`/notes/comments/?note=${noteId}`));
    } catch (e) {
      fail(e);
    }
  };

  const toggle = (note: Note) => {
    if (expanded === note.id) {
      setExpanded(null);
      return;
    }
    setExpanded(note.id);
    setComments([]);
    setCommentBody("");
    void loadComments(note.id);
  };

  const owns = (n: Note) => me?.edit_scope === "all" || n.author === me?.id;
  const canEdit = (n: Note) => can("notes", "edit") && owns(n);
  const canDelete = (n: Note) => can("notes", "delete") && owns(n);
  const canDeleteComment = (c: Comment) =>
    can("notes", "comment") && (me?.edit_scope === "all" || c.author === me?.id);

  const removeNote = async (n: Note) => {
    if (!window.confirm(`Удалить заметку «${n.title}»?`)) return;
    try {
      await api(`/notes/${n.id}/`, { method: "DELETE" });
      toast.push("Заметка удалена");
      if (expanded === n.id) setExpanded(null);
      void load(activeSearch);
    } catch (e) {
      fail(e);
    }
  };

  const addComment = async (e: FormEvent, noteId: number) => {
    e.preventDefault();
    try {
      await api("/notes/comments/", { method: "POST", body: { note: noteId, body: commentBody } });
      setCommentBody("");
      toast.push("Комментарий добавлен (HTML очищен на сервере)");
      void loadComments(noteId);
      void load(activeSearch);
    } catch (err) {
      fail(err);
    }
  };

  const removeComment = async (c: Comment) => {
    try {
      await api(`/notes/comments/${c.id}/`, { method: "DELETE" });
      toast.push("Комментарий удалён");
      void loadComments(c.note);
      void load(activeSearch);
    } catch (e) {
      fail(e);
    }
  };

  return (
    <div className="page">
      <PageHeader code="notes" />

      <div className="panel" style={{ marginBottom: 16 }}>
        <div className="toolbar" style={{ borderBottom: "none", flexWrap: "wrap" }}>
          <form
            className="search-form"
            onSubmit={(e) => {
              e.preventDefault();
              void load(search.trim());
            }}
          >
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Поиск… попробуйте: ' OR '1'='1' --"
            />
            <button className="btn light">Найти</button>
            {activeSearch && (
              <button
                type="button"
                className="btn light"
                onClick={() => {
                  setSearch("");
                  void load();
                }}
              >
                Сброс
              </button>
            )}
          </form>
          {can("notes", "create") && (
            <button className="btn" onClick={() => setCreating(true)}>＋ Заметка</button>
          )}
        </div>
        {activeSearch && (
          <div className="matrix-note">
            🔎 Найдено: {notes.length}. Запрос выполнен через параметризованный ORM —
            SQL-инъекции в поисковой строке обезвреживаются.
          </div>
        )}
      </div>

      {loading ? (
        <div className="panel"><EmptyState text="Загрузка…" /></div>
      ) : notes.length === 0 ? (
        <div className="panel"><EmptyState text="Заметок не найдено" /></div>
      ) : (
        notes.map((n) => (
          <div className="panel note-card" key={n.id}>
            <div className="note-head">
              <button className="link-btn" onClick={() => toggle(n)}>
                {expanded === n.id ? "▾" : "▸"} {n.title}
              </button>
              <div className="row-actions">
                <span className="subcell">💬 {n.comments_count}</span>
                {canEdit(n) && (
                  <button className="icon-btn" title="Редактировать" onClick={() => setEditing(n)}>✏️</button>
                )}
                {canDelete(n) && (
                  <button className="icon-btn danger" title="Удалить" onClick={() => void removeNote(n)}>🗑️</button>
                )}
              </div>
            </div>
            <div className="note-meta">
              {n.author_name}{n.author === me?.id ? " (вы)" : ""} · {fmtDate(n.updated_at)}
            </div>

            {expanded === n.id && (
              <div className="note-body">
                {/* React экранирует текст: даже если бы в БД попал HTML,
                    он отобразился бы как текст, а не выполнился. */}
                <div className="doc-content">{n.body || "Без текста"}</div>

                <div className="comments">
                  <div className="comments-title">Комментарии · {comments.length}</div>
                  {comments.map((c) => (
                    <div className="comment" key={c.id}>
                      <div className="comment-head">
                        <b>{c.author_name}</b>
                        <span className="subcell">{fmtDate(c.created_at)}</span>
                        {canDeleteComment(c) && (
                          <button
                            className="icon-btn danger"
                            title="Удалить комментарий"
                            onClick={() => void removeComment(c)}
                          >
                            🗑️
                          </button>
                        )}
                      </div>
                      <div className="comment-body">{c.body}</div>
                    </div>
                  ))}
                  {can("notes", "comment") && (
                    <form className="comment-form" onSubmit={(e) => void addComment(e, n.id)}>
                      <input
                        value={commentBody}
                        onChange={(e) => setCommentBody(e.target.value)}
                        placeholder="Комментарий… HTML будет очищен, например <script>alert(1)</script>"
                      />
                      <button className="btn" disabled={!commentBody.trim()}>Отправить</button>
                    </form>
                  )}
                </div>
              </div>
            )}
          </div>
        ))
      )}

      {creating && (
        <NoteForm onClose={() => setCreating(false)} onSaved={() => void load(activeSearch)} />
      )}
      {editing && (
        <NoteForm note={editing} onClose={() => setEditing(null)} onSaved={() => void load(activeSearch)} />
      )}
    </div>
  );
}
