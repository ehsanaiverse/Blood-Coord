// auth helpers — browser only, must not be imported in server modules
// Tokens are now stored as httpOnly cookies (set by the backend).
// This module only manages the role and provides API helper functions.

import type {
  DonorProfile,
  DonorSignup,
  RequesterProfile,
  RequesterSignup,
} from "@/types";

const ROLE_KEY = "bc_role";

type Role = "donor" | "requester";

function isBrowser(): boolean {
  return typeof window !== "undefined";
}

export function getRole(): Role | null {
  if (!isBrowser()) return null;
  return (window.localStorage.getItem(ROLE_KEY) as Role) || null;
}

function setRole(role: Role): void {
  if (!isBrowser()) return;
  window.localStorage.setItem(ROLE_KEY, role);
}

function clearRole(): void {
  if (!isBrowser()) return;
  window.localStorage.removeItem(ROLE_KEY);
}

// Keep getToken/setToken/clearTokens for backward compatibility during migration
// These will be phased out as all API calls move to cookie-based auth
export function getToken(_role: Role = "donor"): string | null {
  // Tokens are now in httpOnly cookies — cannot be read from JS.
  // Return null so callers know to rely on cookies.
  return null;
}

export function setToken(role: Role, _token: string): void {
  setRole(role);
}

export function clearTokens(): void {
  clearRole();
}

async function readError(res: Response, fallback: string): Promise<Error> {
  try {
    const body = await res.json() as { detail?: string | Array<{ msg?: string }> };
    if (typeof body.detail === "string" && body.detail) {
      return new Error(body.detail);
    }
    if (Array.isArray(body.detail) && body.detail.length) {
      return new Error(body.detail.map((item) => item.msg).filter(Boolean).join("; "));
    }
  } catch {
    // Response had no JSON body
  }
  return new Error(fallback);
}

function getCsrfToken(): string {
  const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

/**
 * The CSRF cookie is only issued on a GET and expires after an hour, so a
 * form submitted before the first health ping (or after expiry) would have no
 * token. Fetch one on demand before any state-changing request.
 */
export async function ensureCsrfToken(): Promise<string> {
  let token = getCsrfToken();
  if (!token) {
    try {
      // /api/* is proxied to the backend in dev (Vite) and prod (Render
      // rewrite); a bare /health would hit the static site and set no cookie.
      await window.fetch("/api/v1/health", { cache: "no-store", credentials: "include" });
    } catch {
      // backend unreachable — the real request below will surface the error
    }
    token = getCsrfToken();
  }
  return token;
}

async function fetchWithCsrf(url: string, options: RequestInit = {}): Promise<Response> {
  const headers = new Headers(options.headers);
  if (options.method && !["GET", "HEAD", "OPTIONS", "TRACE"].includes(options.method.toUpperCase())) {
    const csrfToken = await ensureCsrfToken();
    if (csrfToken) {
      headers.set("X-CSRF-Token", csrfToken);
    }
  }
  return window.fetch(url, { ...options, headers, credentials: "include" });
}

export const authApi = {
  async resendOtp(role: "donor" | "requester", email: string): Promise<string> {
    const path = role === "donor"
      ? "/api/v1/auth/resend-code"
      : "/api/v1/requester-auth/resend-code";
    const res = await fetchWithCsrf(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    if (!res.ok) {
      throw await readError(res, "Failed to resend code.");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },

  async verifyEmail(role: "donor" | "requester", email: string, code: string): Promise<string> {
    const path = role === "donor"
      ? "/api/v1/auth/verify-email"
      : "/api/v1/requester-auth/verify-email";
    const res = await fetchWithCsrf(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code }),
    });
    if (!res.ok) {
      throw await readError(res, "Verification failed");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },

  async signupDonor(data: DonorSignup): Promise<{ donor: DonorProfile; message: string }> {
    return fetchWithCsrf("/api/v1/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }).then(asJson<{ donor: DonorProfile; message: string }>);
  },

  async loginDonor(email: string, password: string): Promise<void> {
    const body = new URLSearchParams();
    body.append("username", email);
    body.append("password", password);
    const res = await fetchWithCsrf("/api/v1/auth/login", {
      method: "POST",
      body,
    });
    if (!res.ok) {
      throw await readError(res, "Login failed");
    }
    setRole("donor");
  },

  async logoutDonor(): Promise<void> {
    await fetchWithCsrf("/api/v1/auth/logout", { method: "POST" });
    clearRole();
  },

  async refreshDonor(): Promise<void> {
    const res = await fetchWithCsrf("/api/v1/auth/refresh", { method: "POST" });
    if (!res.ok) {
      throw await readError(res, "Refresh failed");
    }
  },

  async getDonorMe(): Promise<DonorProfile> {
    return fetchAuth<DonorProfile>("/api/v1/donors/me");
  },

  async signupRequester(data: RequesterSignup): Promise<{ requester: RequesterProfile; message: string }> {
    return fetchWithCsrf("/api/v1/requester-auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }).then(asJson<{ requester: RequesterProfile; message: string }>);
  },

  async loginRequester(email: string, password: string): Promise<void> {
    const body = new URLSearchParams();
    body.append("username", email);
    body.append("password", password);
    const res = await fetchWithCsrf("/api/v1/requester-auth/login", {
      method: "POST",
      body,
    });
    if (!res.ok) {
      throw await readError(res, "Login failed");
    }
    setRole("requester");
  },

  async logoutRequester(): Promise<void> {
    await fetchWithCsrf("/api/v1/requester-auth/logout", { method: "POST" });
    clearRole();
  },

  async refreshRequester(): Promise<void> {
    const res = await fetchWithCsrf("/api/v1/requester-auth/refresh", { method: "POST" });
    if (!res.ok) {
      throw await readError(res, "Refresh failed");
    }
  },

  async getRequesterMe(): Promise<RequesterProfile> {
    return fetchAuth<RequesterProfile>("/api/v1/requesters/me");
  },

  async forgotPasswordDonor(email: string): Promise<string> {
    const res = await fetchWithCsrf("/api/v1/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    if (!res.ok) {
      throw await readError(res, "Failed to send reset code.");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },

  async verifyResetCodeDonor(email: string, code: string): Promise<string> {
    const res = await fetchWithCsrf("/api/v1/auth/verify-reset-code", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code }),
    });
    if (!res.ok) {
      throw await readError(res, "Invalid or expired code.");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },

  async resetPasswordDonor(email: string, code: string, newPassword: string): Promise<string> {
    const res = await fetchWithCsrf("/api/v1/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code, new_password: newPassword }),
    });
    if (!res.ok) {
      throw await readError(res, "Failed to reset password.");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },

  async forgotPasswordRequester(email: string): Promise<string> {
    const res = await fetchWithCsrf("/api/v1/requester-auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    if (!res.ok) {
      throw await readError(res, "Failed to send reset code.");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },

  async verifyResetCodeRequester(email: string, code: string): Promise<string> {
    const res = await fetchWithCsrf("/api/v1/requester-auth/verify-reset-code", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code }),
    });
    if (!res.ok) {
      throw await readError(res, "Invalid or expired code.");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },

  async resetPasswordRequester(email: string, code: string, newPassword: string): Promise<string> {
    const res = await fetchWithCsrf("/api/v1/requester-auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, code, new_password: newPassword }),
    });
    if (!res.ok) {
      throw await readError(res, "Failed to reset password.");
    }
    const data = await res.json() as { message: string };
    return data.message;
  },
};

async function asJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    throw await readError(res, `Request failed with status ${res.status}`);
  }
  return res.json() as Promise<T>;
}

async function fetchAuth<T>(path: string): Promise<T> {
  const res = await fetchWithCsrf(path, { method: "GET" });
  return asJson<T>(res);
}
