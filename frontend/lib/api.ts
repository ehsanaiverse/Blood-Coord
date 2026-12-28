import { ensureCsrfToken } from "./auth-client";
// fetch wrapper to FastAPI

const API_BASE = ((import.meta as { env?: Record<string, string> }).env?.VITE_API_URL ?? "").replace(/\/+$/, "");
const API_V1 = `${API_BASE}/api/v1`;
const REQUEST_TIMEOUT_MS = 30_000;
const MAX_RETRIES_NETWORK = 1;
const MAX_RETRIES_SERVER = 2;

export class ApiRequestError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
  }
}

export class NetworkError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NetworkError";
  }
}

export class TimeoutError extends Error {
  constructor() {
    super("Request timed out");
    this.name = "TimeoutError";
  }
}

type Options = Omit<RequestInit, "body"> & {
  body?: unknown;
};

function isFormEncoded(body: unknown): body is URLSearchParams {
  return body instanceof URLSearchParams;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function getCsrfToken(): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

async function ensureCsrfToken(): Promise<string> {
  let token = getCsrfToken();
  if (!token && typeof window !== "undefined") {
    await window.fetch(`${API_BASE}/health`, { credentials: "include", cache: "no-store" });
    token = getCsrfToken();
  }
  return token;
}

let inFlightRefresh: Promise<boolean> | null = null;

async function tryRefreshSession(): Promise<boolean> {
  if (typeof window === "undefined") return false;
  const role = window.localStorage.getItem("bc_role");
  if (role !== "donor" && role !== "requester") return false;
  if (inFlightRefresh) return inFlightRefresh;

  inFlightRefresh = (async () => {
    try {
      const csrf = await ensureCsrfToken();
      const refreshPath =
        role === "donor" ? `${API_V1}/auth/refresh` : `${API_V1}/requester-auth/refresh`;
      const res = await window.fetch(refreshPath, {
        method: "POST",
        credentials: "include",
        headers: csrf ? { "X-CSRF-Token": csrf } : {},
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      inFlightRefresh = null;
    }
  })();

  return inFlightRefresh;
}

export async function apiRequest<T>(
  path: string,
  { body, headers, signal, ...rest }: Options = {},
  hasRetriedAuth = false
): Promise<T> {
  const finalHeaders: Record<string, string> = {
    Accept: "application/json",
    ...(headers as Record<string, string> | undefined),
  };

  let fetchBody: BodyInit | undefined;
  if (body !== undefined) {
    if (isFormEncoded(body)) {
      fetchBody = body;
      finalHeaders["Content-Type"] = "application/x-www-form-urlencoded";
    } else {
      finalHeaders["Content-Type"] = "application/json";
      fetchBody = JSON.stringify(body);
    }
  }

  // Tell the backend which role session this call acts as; donor and
  // requester cookies can coexist in one browser.
  const activeRole = typeof window !== "undefined" ? window.localStorage.getItem("bc_role") : null;
  if (activeRole === "donor" || activeRole === "requester") {
    finalHeaders["X-Role"] = activeRole;
  }

  const method = rest.method ?? "GET";
  if (method !== "GET") {
    finalHeaders["X-Requested-With"] = "XMLHttpRequest";
    finalHeaders["X-CSRF-Token"] = await ensureCsrfToken();
  }
  const maxRetries =
    method === "GET"
      ? MAX_RETRIES_NETWORK + MAX_RETRIES_SERVER
      : 0;

  let lastError: Error | undefined;

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    if (attempt > 0) {
      await sleep(500 * attempt);
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

    // Link external signal to internal controller
    let onExternalAbort: (() => void) | undefined;
    if (signal) {
      if (signal.aborted) {
        clearTimeout(timeoutId);
        controller.abort();
      } else {
        onExternalAbort = () => controller.abort();
        signal.addEventListener("abort", onExternalAbort, { once: true });
      }
    }

    try {
      const response = await fetch(`${API_V1}${path}`, {
        ...rest,
        signal: controller.signal,
        headers: finalHeaders,
        body: fetchBody,
        credentials: "include",
        cache: method !== "GET" ? "no-store" : "default",
      });

      clearTimeout(timeoutId);
      if (onExternalAbort && signal) {
        signal.removeEventListener("abort", onExternalAbort);
      }

      if (!response.ok) {
        if (response.status === 401 && !hasRetriedAuth) {
          const refreshed = await tryRefreshSession();
          if (refreshed) {
            return apiRequest<T>(path, { body, headers, signal, ...rest }, true);
          }
        }

        let message = `Request failed with status ${response.status}`;
        try {
          const data = (await response.json()) as { detail?: string };
          if (data?.detail) message = data.detail;
        } catch {
          // fall back to generic message
        }

        // Retry on 5xx
        if (response.status >= 500 && attempt < MAX_RETRIES_SERVER) {
          lastError = new ApiRequestError(response.status, message);
          continue;
        }

        if (response.status >= 500) {
          message = "Something went wrong. Please try again.";
        }

        throw new ApiRequestError(response.status, message);
      }

      if (response.status === 204) {
        return undefined as T;
      }

      return (await response.json()) as T;
    } catch (err: unknown) {
      clearTimeout(timeoutId);
      if (onExternalAbort && signal) {
        signal.removeEventListener("abort", onExternalAbort);
      }

      if (err instanceof ApiRequestError) {
        throw err;
      }

      if (err instanceof DOMException && err.name === "AbortError") {
        if (signal?.aborted) {
          throw err;
        }
        lastError = new TimeoutError();
        continue;
      }

      // Network error — retry
      if (attempt < MAX_RETRIES_NETWORK) {
        lastError = err instanceof Error ? err : new NetworkError(String(err));
        continue;
      }

      throw err instanceof Error ? err : new NetworkError(String(err));
    }
  }

  throw lastError ?? new NetworkError("Request failed");
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "GET", signal }),

  post: <T>(path: string, body?: unknown, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "POST", body, signal }),

  patch: <T>(path: string, body?: unknown, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "PATCH", body, signal }),

  delete: <T>(path: string, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "DELETE", signal }),
};
