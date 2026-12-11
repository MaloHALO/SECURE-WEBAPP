/**
 * API-клиент с CSRF-защитой (double-submit cookie).
 *
 * Cookie csrftoken выдаёт сервер; клиент читает её и прикладывает
 * заголовок X-CSRFToken к каждому изменяющему запросу. Сессионная
 * cookie sessionid — HttpOnly, JavaScript её не видит.
 */
export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function csrfToken(): string {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : "";
}

function extractDetail(data: unknown): string {
  if (!data) return "Ошибка запроса";
  if (typeof data === "string") return data;
  if (typeof data === "object") {
    const obj = data as Record<string, unknown>;
    if (typeof obj.detail === "string") return obj.detail;
    const parts: string[] = [];
    for (const [key, value] of Object.entries(obj)) {
      const text = Array.isArray(value) ? value.join(" ") : String(value);
      parts.push(key === "non_field_errors" ? text : `${key}: ${text}`);
    }
    if (parts.length) return parts.join("; ");
  }
  return "Ошибка запроса";
}

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown; omitCsrf?: boolean } = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (!["GET", "HEAD", "OPTIONS"].includes(method) && !options.omitCsrf) {
    headers["X-CSRFToken"] = csrfToken();
  }

  const response = await fetch(`/api${path}`, {
    method,
    headers,
    credentials: "same-origin",
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(extractDetail(data), response.status);
  }
  return data as T;
}

/** Гарантирует наличие cookie csrftoken перед первым изменяющим запросом. */
export const ensureCsrf = () => api<{ detail: string }>("/auth/csrf/");
