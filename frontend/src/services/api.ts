import type {
  DocumentItem,
  LoginResponse,
  SearchHistoryItem,
  SearchResponse,
  User,
} from "../types";

const API_BASE = "/api/v1";
const TOKEN_KEY = "kb_access_token";

// bcrypt only considers the first 72 bytes of a password (UTF-8 bytes, not chars).
export const PASSWORD_BYTE_LIMIT = 72;

// Kept in sync with the backend message for a seamless redirect to login.
export const SESSION_EXPIRED_MESSAGE =
  "Сессия истекла или была отозвана. Войдите в систему снова.";

const INVALID_CURRENT_PASSWORD_MESSAGE = "Неверный текущий пароль";

export function passwordByteLength(password: string): number {
  return new TextEncoder().encode(password).length;
}

export function isPasswordWithinByteLimit(password: string): boolean {
  return passwordByteLength(password) <= PASSWORD_BYTE_LIMIT;
}

// Thrown on error code `invalid_token`, distinct from a wrong-password error.
export class SessionExpiredError extends Error {
  constructor(message: string = SESSION_EXPIRED_MESSAGE) {
    super(message);
    this.name = "SessionExpiredError";
  }
}

// The token lives in sessionStorage so it is cleared when the tab is closed.
export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
}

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

// Supports the unified `{ error: { message } }` envelope and FastAPI's `{ detail }`.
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

// Clients branch on this stable code instead of parsing localized message text.
export function extractErrorCode(body: unknown): string | null {
  if (!body || typeof body !== "object") {
    return null;
  }
  const envelope = (body as Record<string, unknown>).error;
  if (envelope && typeof envelope === "object") {
    const code = (envelope as Record<string, unknown>).code;
    if (typeof code === "string" && code.trim()) {
      return code;
    }
  }
  return null;
}

async function readErrorMessage(response: Response): Promise<string | null> {
  try {
    return extractErrorMessage(await response.json());
  } catch {
    return null;
  }
}

async function readErrorDetails(
  response: Response,
): Promise<{ message: string | null; code: string | null }> {
  try {
    const body = await response.json();
    return { message: extractErrorMessage(body), code: extractErrorCode(body) };
  } catch {
    return { message: null, code: null };
  }
}

// On a profile-mutation 401, `invalid_token` means an expired session; any other code is a wrong current password.
function raiseProfileUnauthorized(code: string | null): never {
  if (code === "invalid_token") {
    clearToken();
    throw new SessionExpiredError();
  }
  throw new Error(INVALID_CURRENT_PASSWORD_MESSAGE);
}

async function readError(response: Response): Promise<string> {
  return (await readErrorMessage(response)) ?? GENERIC_ERROR;
}

function isBackendUnavailable(status: number): boolean {
  return status === 502 || status === 503 || status === 504;
}

// Performs an authenticated request, handling expired sessions centrally.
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

async function postJson(path: string, payload: unknown): Promise<Response> {
  try {
    return await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    throw new Error(NETWORK_ERROR);
  }
}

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
      throw new Error(serverMessage ?? "Проверьте правильность заполнения полей");
    default:
      if (isBackendUnavailable(response.status)) {
        throw new Error(NETWORK_ERROR);
      }
      throw new Error("Не удалось создать учётную запись. Попробуйте ещё раз");
  }
}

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

export async function fetchCurrentUser(): Promise<User> {
  const response = await authorizedFetch(`${API_BASE}/auth/me`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.json();
}

// Unlike authorizedFetch, a 401 here is a wrong current password, so the response is returned instead of logging out.
async function patchJson(path: string, payload: unknown): Promise<Response> {
  try {
    return await fetch(`${API_BASE}${path}`, {
      method: "PATCH",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(payload),
    });
  } catch {
    throw new Error(NETWORK_ERROR);
  }
}

export async function updateProfile(displayName: string): Promise<User> {
  const response = await patchJson("/auth/profile", {
    display_name: displayName,
  });
  if (response.ok) {
    return response.json();
  }
  const { message, code } = await readErrorDetails(response);
  if (response.status === 401) {
    raiseProfileUnauthorized(code);
  }
  if (response.status === 400 || response.status === 422) {
    throw new Error(message ?? "Проверьте отображаемое имя");
  }
  throw new Error(message ?? "Не удалось сохранить имя. Попробуйте ещё раз");
}

export async function changeUsername(
  newUsername: string,
  currentPassword: string,
): Promise<User> {
  const response = await patchJson("/auth/username", {
    new_username: newUsername,
    current_password: currentPassword,
  });
  if (response.ok) {
    return response.json();
  }
  const { message, code } = await readErrorDetails(response);
  switch (response.status) {
    case 401:
      raiseProfileUnauthorized(code);
    // eslint-disable-next-line no-fallthrough
    case 409:
      throw new Error("Пользователь с таким именем уже существует");
    case 400:
    case 422:
      throw new Error(message ?? "Проверьте правильность заполнения полей");
    default:
      throw new Error(message ?? "Не удалось изменить логин. Попробуйте ещё раз");
  }
}

// On success the backend revokes the token, so the caller must clear the session.
export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  const response = await patchJson("/auth/password", {
    current_password: currentPassword,
    new_password: newPassword,
  });
  if (response.ok) {
    return;
  }
  const { message, code } = await readErrorDetails(response);
  switch (response.status) {
    case 401:
      raiseProfileUnauthorized(code);
    // eslint-disable-next-line no-fallthrough
    case 400:
    case 422:
      throw new Error(message ?? "Проверьте правильность заполнения полей");
    default:
      throw new Error(message ?? "Не удалось изменить пароль. Попробуйте ещё раз");
  }
}

export async function logout(): Promise<void> {
  try {
    await authorizedFetch(`${API_BASE}/auth/logout`, { method: "POST" });
  } catch {
    // Logout must always succeed on the client even if the request fails.
  } finally {
    clearToken();
  }
}

export async function fetchDocuments(): Promise<DocumentItem[]> {
  const response = await authorizedFetch(`${API_BASE}/documents`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.json();
}

// Uses XMLHttpRequest because the Fetch API does not expose upload progress.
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

export async function deleteDocument(id: string): Promise<void> {
  const response = await authorizedFetch(`${API_BASE}/documents/${id}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(await readError(response));
  }
}

// Optionally scoped to a single document, and further to a single source page.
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

export async function fetchSearchHistory(): Promise<SearchHistoryItem[]> {
  const response = await authorizedFetch(`${API_BASE}/search/history`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.json();
}

export async function exportSearchHistory(): Promise<Blob> {
  const response = await authorizedFetch(`${API_BASE}/search/history/export`);
  if (!response.ok) {
    throw new Error(await readError(response));
  }
  return response.blob();
}

// Returns an empty list on failure so suggestions stay a best-effort enhancement.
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
