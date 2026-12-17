import { createContext, useCallback, useContext, useEffect, useMemo, useState, ReactNode } from "react";
import { fetchCurrentUser, login as apiLogin, logout as apiLogout, LoginParams } from "../api/client";
import { clearTokens, getAccessToken } from "./tokenStorage";

export interface AuthUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  school: string | null;
  phone: string;
  profile_photo: string | null;
}

interface AuthState {
  user: AuthUser | null;
  loading: boolean;
  login: (params: LoginParams) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // A stored access token only means a session existed at some point — it
    // may be expired or revoked, so verify it against /me/ (which apiFetch
    // already retries once via refresh on 401) before trusting it.
    (async () => {
      try {
        if (!(await getAccessToken())) return;
        const me = await fetchCurrentUser();
        if (me) {
          setUser(me as unknown as AuthUser);
        } else {
          await clearTokens();
        }
      } catch {
        // Network error or timeout reaching /me/ — treat as "not signed in"
        // rather than leaving an unhandled rejection; the login screen is a
        // safe fallback and the user can retry once connectivity is back.
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const login = useCallback(async (params: LoginParams) => {
    const result = await apiLogin(params);
    const authUser = result.user as unknown as AuthUser;
    setUser(authUser);
    return authUser;
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiLogout();
    } finally {
      setUser(null);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const me = await fetchCurrentUser();
    if (me) setUser(me as unknown as AuthUser);
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, logout, refreshUser }),
    [user, loading, login, logout, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
