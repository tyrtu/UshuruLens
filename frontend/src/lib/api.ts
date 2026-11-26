/**
 * Typed fetch wrapper for the UshuruLens API.
 *
 * - Base path is `/api/v1` (proxied to the FastAPI backend in development).
 * - Attaches `Authorization: Bearer <token>` from sessionStorage.
 * - Parses the backend error envelope `{ error: { code, message, details } }` and throws a
 *   typed {@link ApiError}.
 * - Clears the token and broadcasts an event on `401` so the app can return to the login page.
 */

export const TOKEN_KEY = "ushurulens.token";
export const UNAUTHORIZED_EVENT = "ushurulens:unauthorized";

const API_BASE: string = import.meta.env.VITE_API_BASE ?? "/api/v1";

export function getToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  try {
    window.sessionStorage.setItem(TOKEN_KEY, token);
  } catch {
    /* storage unavailable (private mode) — the session simply won't persist */
  }
}

export function clearToken(): void {
  try {
    window.sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

export interface ApiErrorDetail {
  field?: string;
  message?: string;
}

/** Error thrown for any non-2xx API response, carrying the backend error envelope. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
  };
}

const STATUS_CODES: Record<number, string> = {
  400: "BAD_REQUEST",
  401: "UNAUTHENTICATED",
  403: "FORBIDDEN",
  404: "NOT_FOUND",
  409: "CONFLICT",
  422: "VALIDATION_ERROR",
  429: "RATE_LIMITED",
  500: "INTERNAL_ERROR",
};

const STATUS_MESSAGES: Record<number, string> = {
  400: "The request was malformed.",
  401: "Your session has expired. Please sign in again.",
  403: "You do not have permission to perform this action.",
  404: "The requested resource was not found.",
  409: "The action conflicts with the current state.",
  422: "The request failed validation.",
  429: "Too many requests. Please slow down and try again.",
  500: "Something went wrong on the server.",
};

/** Parse a failed response body into a typed {@link ApiError}. */
export function parseErrorResponse(status: number, body: unknown): ApiError {
  const envelope = (body ?? {}) as ErrorEnvelope;
  const code = envelope.error?.code ?? STATUS_CODES[status] ?? "HTTP_ERROR";
  const message =
    envelope.error?.message ?? STATUS_MESSAGES[status] ?? `Request failed with status ${status}.`;
  return new ApiError(status, code, message, envelope.error?.details);
}

export type QueryValue = string | number | boolean | null | undefined;
export type QueryParams = Record<string, QueryValue | QueryValue[]>;

/** Build a query string, dropping null/undefined/empty values and expanding arrays. */
export function buildQuery(query?: QueryParams): string {
  if (!query) return "";
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (Array.isArray(value)) {
      for (const entry of value) {
        if (entry === undefined || entry === null || entry === "") continue;
        params.append(key, String(entry));
      }
    } else if (value !== undefined && value !== null && value !== "") {
      params.append(key, String(value));
    }
  }
  const serialised = params.toString();
  return serialised ? `?${serialised}` : "";
}

export interface RequestOptions {
  method?: string;
  query?: QueryParams;
  body?: unknown;
  signal?: AbortSignal;
}

async function readBody(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return undefined;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

async function ensureOk(response: Response): Promise<void> {
  if (response.ok || response.status === 204) return;
  let parsed: unknown;
  try {
    parsed = await readBody(response);
  } catch {
    parsed = undefined;
  }
  const error = parseErrorResponse(response.status, parsed);
  if (error.status === 401) {
    clearToken();
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }
  throw error;
}

/** Perform an authenticated JSON request and return the parsed body. */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", query, body, signal } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let payload: string | undefined;
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE}${path}${buildQuery(query)}`, {
    method,
    headers,
    body: payload,
    signal,
  });

  await ensureOk(response);
  return (await readBody(response)) as T;
}

export function apiGet<T>(
  path: string,
  query?: QueryParams,
  options?: Omit<RequestOptions, "method" | "query">,
): Promise<T> {
  return request<T>(path, { ...options, method: "GET", query });
}

export function apiPost<T>(path: string, body?: unknown, query?: QueryParams): Promise<T> {
  return request<T>(path, { method: "POST", body, query });
}

export function apiPatch<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, { method: "PATCH", body });
}

/**
 * Upload a file as `multipart/form-data` to an authenticated endpoint and return the parsed body.
 *
 * The `Content-Type` header is deliberately left unset so the browser adds the correct
 * multipart boundary. Extra scalar `fields` are appended to the form (the backend reads them
 * via FastAPI's `Form`, e.g. `confirm` and `run_analysis`).
 */
export async function uploadFile<T>(
  path: string,
  file: File,
  fields: Record<string, string | number | boolean> = {},
): Promise<T> {
  const form = new FormData();
  form.append("file", file, file.name);
  for (const [key, value] of Object.entries(fields)) {
    form.append(key, String(value));
  }

  const headers: Record<string, string> = { Accept: "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers,
    body: form,
  });

  await ensureOk(response);
  return (await readBody(response)) as T;
}

/** Extract the filename from a `Content-Disposition` header, if present. */
export function filenameFromDisposition(header: string | null): string | null {
  if (!header) return null;
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(header);
  return match ? decodeURIComponent(match[1]) : null;
}

function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

/**
 * Download a CSV export, preserving the caller's filters. Returns the resolved filename so the
 * caller can surface a confirmation message.
 */
export async function downloadCsv(
  path: string,
  query?: QueryParams,
  fallbackName = "export.csv",
): Promise<string> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${API_BASE}${path}${buildQuery(query)}`, { headers });
  await ensureOk(response);

  const blob = await response.blob();
  const filename = filenameFromDisposition(response.headers.get("Content-Disposition")) ?? fallbackName;
  triggerDownload(blob, filename);
  return filename;
}
