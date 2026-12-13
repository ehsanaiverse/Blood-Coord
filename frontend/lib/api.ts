import { ensureCsrfToken } from "./auth-client";
// fetch wrapper to FastAPI

const API_V1 = "/api/v1";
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
  token?: string | null;  // Kept for backward compatibility, ignored for cookie-based auth
};

function isFormEncoded(body: unknown): body is URLSearchParams {
  return body instanceof URLSearchParams;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function apiRequest<T>(
  path: string,
  { body, token, headers, signal, ...rest }: Options = {}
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
  get: <T>(path: string, token?: string | null, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "GET", token, signal }),

  post: <T>(path: string, body?: unknown, token?: string | null, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "POST", body, token, signal }),

  patch: <T>(path: string, body?: unknown, token?: string | null, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "PATCH", body, token, signal }),

  delete: <T>(path: string, token?: string | null, signal?: AbortSignal) =>
    apiRequest<T>(path, { method: "DELETE", token, signal }),
};
