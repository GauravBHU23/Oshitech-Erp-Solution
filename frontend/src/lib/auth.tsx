"use client";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { Role, User } from "./types";

interface AuthCtx {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string, allowedRoles: Role[], captcha: LoginChallenge) => Promise<User | AdminOtpChallenge>;
  verifyAdminOtp: (challengeId: string, code: string, allowedRoles: Role[]) => Promise<User>;
  logout: (reason?: "idle") => Promise<void>;
  refreshUser: () => Promise<User>;
}

type LoginChallenge = { captcha_id: string; captcha: string; turnstile_token: string; authenticator_code?: string };
export type AdminOtpChallenge = { code: "admin_email_otp_required"; challenge_id: string; email_hint: string; detail: string; expires_in: number; resend_after: number };
export type LoginRecord = { id: string; created_at: string; ip_address: string | null; browser: string; os: string; device: string; city: string; region: string; country: string; location: string };
export const LAST_SIGN_IN_KEY = "oshitech-last-sign-in";

const Ctx = createContext<AuthCtx | null>(null);
const AUTH_SYNC_KEY = "oshitech-auth-sync";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const authRevision = useRef(0);

  const clearLocalSession = useCallback(() => {
    authRevision.current += 1;
    setUser(null);
    setLoading(false);
  }, []);

  const checkSession = useCallback(async (hideCurrentUser = false) => {
    const revision = ++authRevision.current;
    if (hideCurrentUser) {
      setUser(null);
      setLoading(true);
    }

    try {
      const currentUser = await api<User>("/auth/me/");
      if (revision === authRevision.current) setUser(currentUser);
    } catch {
      if (revision === authRevision.current) setUser(null);
    } finally {
      if (revision === authRevision.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void checkSession();
    const restoredFromCache = (event: PageTransitionEvent) => {
      if (event.persisted) void checkSession(true);
    };
    const expired = () => {
      try { window.sessionStorage.setItem("oshitech-logout-reason", "expired"); } catch { /* ignore */ }
      clearLocalSession();
      try { window.localStorage.setItem(AUTH_SYNC_KEY, String(Date.now())); } catch { /* ignore */ }
    };
    const syncAuth = (event: StorageEvent) => {
      if (event.key !== AUTH_SYNC_KEY) return;
      clearLocalSession();
    };
    window.addEventListener("pageshow", restoredFromCache);
    window.addEventListener("auth:expired", expired);
    window.addEventListener("storage", syncAuth);
    return () => {
      window.removeEventListener("pageshow", restoredFromCache);
      window.removeEventListener("auth:expired", expired);
      window.removeEventListener("storage", syncAuth);
    };
  }, [checkSession, clearLocalSession]);

  const login = useCallback(async (email: string, password: string, allowedRoles: Role[], captcha: LoginChallenge): Promise<User | AdminOtpChallenge> => {
    authRevision.current += 1;
    setLoading(false);
    const r = await api<{ user: User; last_sign_in?: LoginRecord | null } | AdminOtpChallenge>("/auth/login/", {
      method: "POST",
      body: { email, password, portal_role: allowedRoles[0], ...captcha },
      silent: true,
    });
    if ("code" in r && r.code === "admin_email_otp_required") return r;
    return finishLogin(r as { user: User; last_sign_in?: LoginRecord | null }, allowedRoles);
  }, []);

  const finishLogin = async (r: { user: User; last_sign_in?: LoginRecord | null }, allowedRoles: Role[]) => {
    if (!allowedRoles.includes(r.user.role)) {
      await api("/auth/logout/", { method: "POST" }).catch(() => {});
      authRevision.current += 1;
      setUser(null);
      setLoading(false);
      throw new Error("Unable to sign in. Check your credentials or contact your administrator.");
    }
    if ("last_sign_in" in r) {
      try { window.sessionStorage.setItem(LAST_SIGN_IN_KEY, JSON.stringify(r.last_sign_in ?? null)); } catch { /* ignore */ }
    }
    setUser(r.user);
    return r.user;
  };

  const verifyAdminOtp = useCallback(async (challengeId: string, code: string, allowedRoles: Role[]): Promise<User> => {
    authRevision.current += 1;
    const r = await api<{ user: User; last_sign_in?: LoginRecord | null }>("/auth/login/verify-otp/", {
      method: "POST", body: { challenge_id: challengeId, code }, silent: true,
    });
    return finishLogin(r, allowedRoles);
  }, []);

  const logout = useCallback(async (reason?: "idle") => {
    if (reason === "idle") clearLocalSession();
    try {
      await api("/auth/logout/", { method: "POST", silent: true });
    } catch (error) {
      if (reason !== "idle") throw error;
    }
    if (reason !== "idle") clearLocalSession();
    try { window.localStorage.setItem(AUTH_SYNC_KEY, String(Date.now())); } catch { /* ignore */ }
  }, [clearLocalSession]);

  const refreshUser = useCallback(async () => {
    const current = await api<User>("/auth/me/");
    setUser(current);
    return current;
  }, []);

  return <Ctx.Provider value={{ user, loading, login, verifyAdminOtp, logout, refreshUser }}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth must be used inside AuthProvider");
  return c;
}
