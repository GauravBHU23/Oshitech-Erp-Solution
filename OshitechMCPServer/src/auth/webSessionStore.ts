import { randomBytes } from "node:crypto";

export const WEB_SESSION_IDLE_MINUTES = 30;
export const WEB_SESSION_MAX_HOURS = 12;
export const WEB_SESSION_IDLE_MS = WEB_SESSION_IDLE_MINUTES * 60 * 1000;
export const WEB_SESSION_MAX_MS = WEB_SESSION_MAX_HOURS * 60 * 60 * 1000;
export const WEB_CSRF_COOKIE = "osh_mcp_csrf";

const MAX_FAILED_ATTEMPTS = 5;
const LOCKOUT_MS = 15 * 60 * 1000;
const MAX_SESSIONS = 1000;
const OTP_CHALLENGE_TTL_MS = 10 * 60 * 1000;

export interface SafeErpUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  school: string | null;
  phone?: string;
}

export interface WebSessionRecord {
  sid: string;
  user: SafeErpUser;
  accessToken: string;
  refreshToken?: string;
  upstreamCsrfToken?: string;
  refreshCookieName?: string;
  createdAt: number;
  lastSeenAt: number;
  refreshInFlight: Promise<string | null> | null;
}

interface PendingOtpChallenge {
  id: string;
  backendChallengeId: string;
  emailHint: string;
  expiresAt: number;
  ip: string;
}

interface LockoutEntry {
  failures: number;
  lockedUntil: number;
  lastAttemptAt: number;
}

const sessions = new Map<string, WebSessionRecord>();
const otpChallenges = new Map<string, PendingOtpChallenge>();
const lockouts = new Map<string, LockoutEntry>();

const cleanupTimer = setInterval(() => {
  const now = Date.now();
  for (const [sid, s] of sessions.entries()) {
    if (now - s.lastSeenAt > WEB_SESSION_IDLE_MS || now - s.createdAt > WEB_SESSION_MAX_MS) {
      sessions.delete(sid);
    }
  }
  for (const [id, c] of otpChallenges.entries()) {
    if (c.expiresAt <= now) otpChallenges.delete(id);
  }
  for (const [k, l] of lockouts.entries()) {
    if (l.lockedUntil <= now && now - l.lastAttemptAt > LOCKOUT_MS) {
      lockouts.delete(k);
    }
  }
}, 60_000);
cleanupTimer.unref();

export function sessionCookieName(isHttps: boolean): string {
  return isHttps ? "__Host-osh_mcp_session" : "osh_mcp_session";
}

export function createCsrfToken(): string {
  return randomBytes(24).toString("base64url");
}

export function createWebSession(input: {
  user: SafeErpUser;
  accessToken: string;
  refreshToken?: string;
  upstreamCsrfToken?: string;
  refreshCookieName?: string;
}): WebSessionRecord {
  if (sessions.size >= MAX_SESSIONS) {
    const oldest = sessions.keys().next().value;
    if (oldest) sessions.delete(oldest);
  }
  const now = Date.now();
  const record: WebSessionRecord = {
    sid: randomBytes(32).toString("base64url"),
    user: input.user,
    accessToken: input.accessToken,
    refreshToken: input.refreshToken,
    upstreamCsrfToken: input.upstreamCsrfToken,
    refreshCookieName: input.refreshCookieName,
    createdAt: now,
    lastSeenAt: now,
    refreshInFlight: null,
  };
  sessions.set(record.sid, record);
  return record;
}

export function getActiveWebSession(sid: string | undefined): WebSessionRecord | null {
  if (!sid) return null;
  const record = sessions.get(sid);
  if (!record) return null;
  const now = Date.now();
  if (now - record.lastSeenAt > WEB_SESSION_IDLE_MS || now - record.createdAt > WEB_SESSION_MAX_MS) {
    sessions.delete(sid);
    return null;
  }
  record.lastSeenAt = now;
  return record;
}

export function updateWebSessionTokens(
  sid: string,
  tokens: { access?: string; refresh?: string; upstreamCsrfToken?: string; refreshCookieName?: string },
): void {
  const record = sessions.get(sid);
  if (!record) return;
  if (tokens.access) record.accessToken = tokens.access;
  if (tokens.refresh) record.refreshToken = tokens.refresh;
  if (tokens.upstreamCsrfToken) record.upstreamCsrfToken = tokens.upstreamCsrfToken;
  if (tokens.refreshCookieName) record.refreshCookieName = tokens.refreshCookieName;
  record.lastSeenAt = Date.now();
}

export function destroyWebSession(sid: string | undefined): WebSessionRecord | null {
  if (!sid) return null;
  const existing = sessions.get(sid) ?? null;
  sessions.delete(sid);
  return existing;
}

export function sessionMetadata(record: WebSessionRecord) {
  return {
    idle_minutes: WEB_SESSION_IDLE_MINUTES,
    max_hours: WEB_SESSION_MAX_HOURS,
    expires_at: Math.floor((record.createdAt + WEB_SESSION_MAX_MS) / 1000),
    idle_expires_at: Math.floor((record.lastSeenAt + WEB_SESSION_IDLE_MS) / 1000),
  };
}

export function storeOtpChallenge(input: {
  backendChallengeId: string;
  emailHint: string;
  ip: string;
}): PendingOtpChallenge {
  const id = randomBytes(24).toString("base64url");
  const record: PendingOtpChallenge = {
    id,
    backendChallengeId: input.backendChallengeId,
    emailHint: input.emailHint,
    ip: input.ip,
    expiresAt: Date.now() + OTP_CHALLENGE_TTL_MS,
  };
  otpChallenges.set(id, record);
  return record;
}

export function getOtpChallenge(id: string | undefined): PendingOtpChallenge | null {
  if (!id) return null;
  const record = otpChallenges.get(id);
  if (!record) return null;
  if (record.expiresAt <= Date.now()) {
    otpChallenges.delete(id);
    return null;
  }
  return record;
}

export function deleteOtpChallenge(id: string | undefined): void {
  if (id) otpChallenges.delete(id);
}

export function checkLoginLockout(key: string): boolean {
  const entry = lockouts.get(key);
  if (!entry) return false;
  if (entry.lockedUntil > Date.now()) return true;
  if (entry.lockedUntil > 0 && entry.lockedUntil <= Date.now()) {
    lockouts.delete(key);
  }
  return false;
}

export function recordFailedLogin(key: string): void {
  const now = Date.now();
  const entry = lockouts.get(key) ?? { failures: 0, lockedUntil: 0, lastAttemptAt: now };
  entry.failures += 1;
  entry.lastAttemptAt = now;
  if (entry.failures >= MAX_FAILED_ATTEMPTS) {
    entry.lockedUntil = now + LOCKOUT_MS;
  }
  lockouts.set(key, entry);
}

export function clearFailedLogin(key: string): void {
  lockouts.delete(key);
}
