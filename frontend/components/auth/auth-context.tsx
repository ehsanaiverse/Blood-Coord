import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { authApi, clearTokens, getRole } from "@/lib/auth-client";
import type { DonorProfile, RequesterProfile } from "@/types";

type Role = "donor" | "requester";

type User = DonorProfile | RequesterProfile;

interface AuthContextValue {
  role: Role | null;
  user: User | null;
  loading: boolean;
  login: (role: Role) => void;
  logout: () => void;
  refresh: () => Promise<void>;
}

const TOKEN_REFRESH_INTERVAL_MS = 27 * 60 * 1000; // Refresh 3 mins before 30-min expiry

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [role, setRole] = useState<Role | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const abortRef = useRef<AbortController | null>(null);
  const lastRefreshedAtRef = useRef<number>(Date.now());
  const refreshingPromiseRef = useRef<Promise<void> | null>(null);

  const silentRefreshToken = useCallback(async () => {
    const currentRole = getRole();
    if (!currentRole) return;
    if (refreshingPromiseRef.current) return refreshingPromiseRef.current;

    const promise = (async () => {
      try {
        if (currentRole === "donor") {
          await authApi.refreshDonor();
        } else {
          await authApi.refreshRequester();
        }
        lastRefreshedAtRef.current = Date.now();
      } catch {
        // Keep current session state on transient network failure; 401 handler handles expired refresh tokens
      } finally {
        refreshingPromiseRef.current = null;
      }
    })();

    refreshingPromiseRef.current = promise;
    return promise;
  }, []);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    const currentRole = getRole();
    if (!currentRole) {
      setUser(null);
      setRole(null);
      setLoading(false);
      return;
    }

    try {
      // Validate current access token first instead of rotating on every page visit
      if (currentRole === "donor") {
        try {
          setUser(await authApi.getDonorMe());
        } catch {
          await authApi.refreshDonor();
          setUser(await authApi.getDonorMe());
        }
      } else {
        try {
          setUser(await authApi.getRequesterMe());
        } catch {
          await authApi.refreshRequester();
          setUser(await authApi.getRequesterMe());
        }
      }
      lastRefreshedAtRef.current = Date.now();
      setRole(currentRole);
    } catch {
      if (!signal?.aborted) {
        setUser(null);
        setRole(null);
        clearTokens();
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    if (!role || !user) return;

    const checkAndRefresh = () => {
      if (Date.now() - lastRefreshedAtRef.current >= TOKEN_REFRESH_INTERVAL_MS) {
        void silentRefreshToken();
      }
    };

    const intervalId = window.setInterval(() => {
      void silentRefreshToken();
    }, TOKEN_REFRESH_INTERVAL_MS);

    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        checkAndRefresh();
      }
    };

    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("focus", checkAndRefresh);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("focus", checkAndRefresh);
    };
  }, [role, user, silentRefreshToken]);

  const login = useCallback((newRole: Role) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    void (async () => {
      try {
        if (newRole === "donor") {
          setUser(await authApi.getDonorMe());
        } else {
          setUser(await authApi.getRequesterMe());
        }
        lastRefreshedAtRef.current = Date.now();
        setRole(newRole);
      } catch {
        if (!controller.signal.aborted) {
          setUser(null);
          setRole(null);
          clearTokens();
        }
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
        }
        setLoading(false);
      }
    })();
  }, []);

  const logout = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    // Clear cookies via API
    const role = getRole();
    if (role === "donor") {
      authApi.logoutDonor().catch(() => {});
    } else if (role === "requester") {
      authApi.logoutRequester().catch(() => {});
    }
    clearTokens();
    setRole(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ role, user, loading, login, logout, refresh }),
    [role, user, loading, login, logout, refresh]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
