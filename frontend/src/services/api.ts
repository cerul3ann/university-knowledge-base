import type {
  DocumentItem,
  LoginResponse,
  SearchHistoryItem,
  SearchResponse,
  User,
} from "../types";

const API_BASE = "/api/v1";
const TOKEN_KEY = "kb_access_token";

// The token lives in sessionStorage so it is cleared when the tab is closed
// and is never persisted to disk or sent as a cookie.
export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
}

// Notified whenever the server rejects the current token so the app can send
// the user back to the login screen.
let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function authHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = getToken();
  return token ? { ...extra, Authorization: `Bearer ${token}` } : extra;
}

const GENERIC_ERROR = "Произошла ошибка";
const NETWORK_ERROR = "Не удалось связаться с сервером. Попробуйте позже";

/**
 * Pull a human-readable message out of a parsed error body.
 *
 * Supports the API's unified `{ "error": { "message": ... } }` envelope as well
 * as FastAPI's default `{ "detail": ... }` shapes, returning `null` when no
 * usable text is present.
 */
export function extractErrorMessage(body: unknown): string | null {
  if (!body || typeof body !== "object") {
    return null;
  }
  const data = body as Record<string, unknown>;

  const envelope = data.error;
  if (envelope && typeof envelope === "object") {
    const message = (envelope as Record<string, unknown>).message;
    if (typeof message === "string" && message.trim()) {
      return message;
    }
  }

  const detail = data.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as Record<string, unknown>;
    if (typeof first?.msg === "string" && first.msg.trim()) {
      return first.msg;
    }
  }

  if (typeof data.message === "string" && data.message.trim()) {
    return data.message;
  }
  return null;
}

/** Read an error message from a response body, or `null` if it is not JSON. */
async function readErrorMessage(response: Response): Promise<string | null> {
  try {
    return extractErrorMessage(await response.json());
  } catch {
    return null;
  }
}

/** Extract a human-readable message from a backend error response. */
async function readError(response: Response): Promise<string> {
  return (await readErrorMessage(response)) ?? GENERIC_ERROR;
}

/** True for gateway statuses Nginx returns while the backend is unavailable. */
function isBackendUnavailable(status: number): boolean {
  return status === 502 || status === 503 || status === 504;
}

/** Perform an authenticated request, handling expired sessions centrally. */
async function authorizedFetch(
  input: string,
  init: RequestInit = {},
): Promise<Response> {
  const response = await fetch(input, {
    ...init,
    headers: authHeaders(init.headers as Record<string, string>),
  });
  if (response.status === 401) {
    clearToken();
    unauthorizedHandler?.();
    throw new Error("Сессия истекла. Войдите снова.");
  }
  return response;
}

/** POST a JSON body, converting a failed fetch into a clear network error. */
async function postJson(path: string, payload: unknown): Promise<Response> {
  try {
    return await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    // A rejected fetch means the request never reached the server.
    throw new Error(NETWORK_ERROR);
  }
}

/** Register a new account. Does not log the user in. */
export async function register(username: string, password: string): Promise<void> {
  const response = await postJson("/auth/register", { username, password });
  if (response.ok) {
    return;
  }
  const serverMessage = await readErrorMessage(response);
  switch (response.status) {
    case 409:
      throw new Error("Пользователь с таким именем уже существует");
    case 400:
    case 422:
      // Surface the server's field-level message when it is available.
      throw new Error(serverMessage ?? "Проверьте правильность заполнения полей");
    default:
      if (isBackendUnavailable(response.status)) {
        throw new Error(NETWORK_ERROR);
      }
      throw new Error("Не удалось создать учётную запись. Попробуйте ещё раз");
  }
}

/** Authenticate and return the access token together with user identity. */
export async function login(
  username: string,
  password: string,
): Promise<LoginResponse> {
  const response = await postJson("/auth/login", { username, password });
  if (response.ok) {
    return response.json();
  }
  const serverMessage = await readErrorMessage(response);
  switch (response.status) {
    case 401:
      throw new Error("Неверное имя пользователя или пароль");
    case 400:
    case 422:
      throw new Error(serverMessage ?? "Проверьте правильность заполнения полей");
    default:
      if (isBackendUnavailable(response.status)) {
        throw new Error(NETWORK_ERROR);
      }
      throw new Error("Не удалось войти. Попробуйте ещё раз");
  }
}

/** Return the currently authenticated user, or throw if the token is invalid. */
export async function fetchCurrentUser(): Promise<User> {
  const response = await authorizedFetch(`${API_BASE}/auth/me`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.json();
}

/** Invalidate the current session on the client. */
export async function logout(): Promise<void> {
  try {
    await authorizedFetch(`${API_BASE}/auth/logout`, { method: "POST" });
  } catch {
    // Logout must always succeed on the client even if the request fails.
  } finally {
    clearToken();
  }
}

/** Fetch the list of the current user's documents, newest first. */
export async function fetchDocuments(): Promise<DocumentItem[]> {
  const response = await authorizedFetch(`${API_BASE}/documents`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.json();
}

/**
 * Upload a single file, reporting progress through a callback.
 *
 * Uses XMLHttpRequest because the Fetch API does not expose upload progress.
 */
export function uploadDocument(
  file: File,
  onProgress: (percent: number) => void,
): Promise<DocumentItem> {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("file", file);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/documents/upload`);
    const token = getToken();
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      if (xhr.status === 401) {
        clearToken();
        unauthorizedHandler?.();
        reject(new Error("Сессия истекла. Войдите снова."));
        return;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        try {
          reject(new Error(JSON.parse(xhr.responseText)?.error?.message));
        } catch {
          reject(new Error("Не удалось загрузить файл"));
        }
      }
    };
    xhr.onerror = () => reject(new Error("Сетевая ошибка при загрузке"));
    xhr.send(formData);
  });
}

/** Delete an uploaded document and its indexed content by id. */
export async function deleteDocument(id: string): Promise<void> {
  const response = await authorizedFetch(`${API_BASE}/documents/${id}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(await readError(response));
  }
}

/**
 * Run a paginated search query.
 *
 * When `documentId` is provided the search is limited to that single document;
 * otherwise it covers all of the current user's documents. When `sourcePage` is
 * provided the search is further limited to chunks from that page.
 */
export async function search(
  query: string,
  page: number,
  limit = 10,
  documentId?: string | null,
  sourcePage?: number | null,
): Promise<SearchResponse> {
  const params = new URLSearchParams({
    q: query,
    page: String(page),
    limit: String(limit),
  });
  if (documentId) {
    params.set("document_id", documentId);
  }
  if (sourcePage != null) {
    params.set("source_page", String(sourcePage));
  }
  const response = await authorizedFetch(`${API_BASE}/search?${params.toString()}`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.json();
}

/** Fetch the current user's most recent search queries. */
export async function fetchSearchHistory(): Promise<SearchHistoryItem[]> {
  const response = await authorizedFetch(`${API_BASE}/search/history`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.json();
}

/**
 * Download the current user's search history as a CSV Blob.
 *
 * The backend returns a UTF-8 (BOM) CSV; the caller turns the Blob into a
 * client-side download. No CSV is ever stored by the application.
 */
export async function exportSearchHistory(): Promise<Blob> {
  const response = await authorizedFetch(`${API_BASE}/search/history/export`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.blob();
}

/**
 * Fetch up to five autocomplete suggestions from the user's own history.
 *
 * Returns an empty list for short prefixes or when the request fails, so the
 * caller can treat suggestions as a best-effort enhancement.
 */
export async function fetchSuggestions(prefix: string): Promise<string[]> {
  const params = new URLSearchParams({ q: prefix });
  try {
    const response = await authorizedFetch(
      `${API_BASE}/search/suggestions?${params.toString()}`,
    );
    if (!response.ok) {
      return [];
    }
    const body = (await response.json()) as { items?: string[] };
    return Array.isArray(body.items) ? body.items : [];
  } catch {
    return [];
  }
}
