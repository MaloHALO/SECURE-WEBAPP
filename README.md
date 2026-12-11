# SecureNotes — веб-приложение с защитой от XSS, SQL-инъекций, CSRF и RBAC

Небольшой законченный проект, демонстрирующий **защиту от основных веб-уязвимостей**
и **разграничение прав доступа**. Главная особенность — интерактивный **полигон атак**:
прямо в интерфейсе можно «атаковать» приложение (XSS-пейлоад в комментарий,
SQL-инъекция в поиск, запрос без CSRF-токена, подбор пароля) и увидеть, как каждая
защита срабатывает, а событие попадает в журнал безопасности.

**Стек:** Python · Django 5 + DRF · TypeScript · React 18 + Vite · SQLite.

---

## 1. Реализованные защиты

| Уязвимость | Механизм защиты | Где в коде |
|---|---|---|
| **Хранимый XSS** | 3 рубежа: серверная очистка всего HTML из ввода → экранирование вывода React (без `dangerouslySetInnerHTML`) → CSP `script-src 'self'` (запрет inline-скриптов) | `core/security.py: sanitize_text`, `notes/views.py`, `index.html` (meta CSP) |
| **SQL-инъекции** | Все запросы — параметризованный Django ORM: ввод передаётся значениями `%s`, никогда не конкатенируется в SQL. Сигнатуры инъекций дополнительно логируются | `notes/views.py: get_queryset`, `core/security.py: detect_sqli` |
| **CSRF** | Сессионная аутентификация + double-submit cookie: cookie `csrftoken` + обязательный заголовок `X-CSRFToken` на каждом POST/PATCH/DELETE, **включая логин**. Ротация токена при входе/выходе, `SameSite=Lax` | `core/auth.py`, `core/middleware.py`, `core/views.py: LoginView`, `frontend/src/api.ts` |
| **Кража сессии через XSS** | Cookie `sessionid` — `HttpOnly` (JavaScript её не видит) | `config/settings.py` |
| **Подбор пароля** | Скользящее окно: не более 5 попыток входа за 60 с на связку IP+логин → HTTP 429 | `core/security.py: throttle_check`, `core/views.py` |
| **Слабые пароли** | PBKDF2-SHA256 с солью (1 000 000 итераций), валидаторы длины/словарных/цифровых паролей | `config/settings.py`, `access/serializers.py` |
| **Несанкционированный доступ** | RBAC: роли × модули × действия + объектные правила («только свои»), проверка на сервере при каждом запросе | `core/permissions.py`, `notes/views.py` |
| **MIME-сниффинг, кликджекинг** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `Referrer-Policy`, COOP | `core/middleware.py: SecurityHeadersMiddleware` |
| **Незаметность атак** | Журнал безопасности: XSS, SQLi, CSRF, подбор пароля, отказы RBAC — с полезной нагрузкой, IP и результатом | `core/models.py: SecurityEvent` |

## 2. Ролевая модель

| Право | Администратор | Модератор | Пользователь | Наблюдатель |
|---|:---:|:---:|:---:|:---:|
| notes.view | ✅ | ✅ | ✅ | ✅ |
| notes.create / comment | ✅ | ✅ | ✅ | — |
| notes.edit / delete | ✅ | ✅ | ✅* | — |
| access.view (пользователи, матрица, журнал) | ✅ | ✅ | — | — |
| access.create / edit / delete | ✅ | — | — | — |
| lab.view / run | ✅ | ✅ | ✅ | ✅ |
| **Область изменения** | все | все | только свои | — |

\* Пользователь меняет/удаляет только свои заметки и комментарии; модератор — любые.
Защита от блокировки: нельзя сменить роль себе или удалить свою учётную запись.

## 3. Полигон атак (модуль «Полигон»)

Четыре интерактивные проверки, использующие **те же механизмы защиты, что и боевые эндпоинты**:

1. **XSS** — вводите `<script>alert(1)</script><img src=x onerror=...>`; сервер показывает,
   что осталось бы в БД после очистки (только текст), и пишет событие в журнал.
2. **SQL-инъекция** — `' OR '1'='1' --` или `'; DROP TABLE notes_note; --` в поиск:
   0 совпадений, структура SQL не изменилась, таблица цела.
3. **CSRF** — два запроса: без заголовка `X-CSRFToken` → 403 (событие в журнале),
   с токеном → 200.
4. **Подбор пароля** — 7 попыток входа: первые 5 → 401, далее 429.

Вкладки «Меры защиты» (каталог механизмов) и «Журнал безопасности»
(для администратора и модератора, с фильтром по типу события).

## 4. Архитектура

```
Браузер (React SPA, CSP meta)
  │  cookie: sessionid (HttpOnly) + csrftoken (читает JS)
  │  каждый POST/PATCH/DELETE: заголовок X-CSRFToken
  ▼  /api/* — единый origin через Vite-прокси
Django + DRF
  ├── core: User/Role/Permission, SecurityEvent,
  │         sanitize_text, detect_sqli, throttle_check,
  │         CsrfSessionAuthentication, DevCsrfMiddleware,
  │         SecurityHeadersMiddleware
  ├── notes: заметки + комментарии (очистка ввода, ORM-поиск, RBAC+объектные правила)
  ├── access: пользователи, матрица прав, журнал безопасности
  └── lab: безопасные симуляции атак + каталог мер защиты
```

Порядок проверки запроса: CSRF-токен → сессия → право роли → объектное правило → выполнение.
Отказ на любом шаге (кроме CSRF до аутентификации) фиксируется в журнале.

## 5. Запуск

```bash
# Backend (порт 8001)
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py seed
python manage.py runserver 0.0.0.0:8001

# Frontend (порт 5174, проксирует /api на 8001)
cd frontend
npm install
npm run dev

# Сквозная проверка защит (24 сценария)
python3 scripts/smoke_test.py
```

Открыть http://localhost:5174.

## 6. Демо-учётные записи

| Логин / пароль | Роль | Что видно |
|---|---|---|
| `admin` / `admin123` | Администратор | всё + журнал безопасности + управление пользователями |
| `moderator` / `moderator123` | Модератор | модерация любого контента, журнал; пользователи — только чтение |
| `user` / `user123` | Пользователь | свои заметки/комментарии, полигон |
| `user2` / `user123` | Пользователь | второй пользователь для проверки объектных правил |
| `viewer` / `viewer123` | Наблюдатель | только чтение + полигон |

**Сценарий демонстрации:** войдите как `user` → отправьте комментарий
`<script>alert('XSS')</script>` → скрипт не выполнится, в ленте останется только текст →
войдите как `admin` → «Полигон → Журнал безопасности»: событие XSS с полезной нагрузкой.
Затем на полигоне запустите SQL-инъекцию и CSRF-запрос без токена.

## 7. Отличия dev-режима от production

Единственная поблажка dev-режима: в `DevCsrfMiddleware` при `DEBUG=True` отключена
сверка Origin/Referer с хостом (за dev-прокси они не совпадают). **Проверка CSRF-токена
остаётся обязательной всегда.** Для production (`DEBUG=False`):

```python
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# SECRET_KEY — из переменных окружения; ALLOWED_HOSTS — конкретные домены;
# CORS — только доверенные origin; СУБД — PostgreSQL.
```

## 8. Структура проекта

```
secure-webapp/
├── backend/
│   ├── config/            # settings (cookies, хеши, middleware), urls
│   ├── core/              # RBAC, журнал, санитизация, CSRF, заголовки, троттлинг
│   ├── notes/             # заметки + комментарии
│   ├── access/            # пользователи, матрица, журнал
│   └── lab/               # полигон атак
├── frontend/
│   └── src/
│       ├── api.ts         # fetch + X-CSRFToken из cookie
│       ├── auth.tsx       # сессия: me / modules / can()
│       └── pages/         # Login, Notes, Lab (полигон), Access
└── scripts/smoke_test.py  # 24 сквозные проверки защит
```
