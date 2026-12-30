import { config } from "../config.ts";

export interface SessionTokensInput {
  access?: string | null;
  refresh?: string | null;
  csrfToken?: string | null;
  refreshCookieName?: string | null;
}

export interface SessionStatus {
  enabled: boolean;
  has_access_token: boolean;
  has_refresh_token: boolean;
  has_csrf_token: boolean;
  source: "memory" | "env" | "none" | "disabled";
  updated_at: string | null;
}

/**
 * In-memory Session & Auto-Refresh Manager.
 * - Disabled by default (ALLOW_SHARED_SESSION=false) on public multi-user deployments
 *   to prevent cross-user session leakage between callers sharing X-MCP-API-Key.
 * - Never persists secrets to disk and never logs or returns raw tokens in status.
 * - Uses a single-flight lock so concurrent 401s trigger only ONE refresh request
 *   (matching Django/FastAPI's refresh-token lock that returns 409 on duplicates).
 */
class SessionManager {
  private enabled: boolean = config.allowSharedSession;
  private accessToken: string | null = null;
  private refreshToken: string | null = null;
  private csrfToken: string | null = null;
  private refreshCookieName: string | null = null;
  private updatedAt: string | null = null;
  private refreshInFlight: Promise<string | null> | null = null;

  isEnabled(): boolean {
    return this.enabled;
  }

  setEnabled(enabled: boolean): void {
    this.enabled = enabled;
    if (!enabled) {
      this.clearSession();
    }
  }

  setSession(tokens: SessionTokensInput): SessionStatus {
    if (!this.enabled) {
      return this.getStatus();
    }
    if (tokens.access !== undefined) {
      this.accessToken = tokens.access?.trim() || null;
    }
    if (tokens.refresh !== undefined) {
      this.refreshToken = tokens.refresh?.trim() || null;
    }
    if (tokens.csrfToken !== undefined) {
      this.csrfToken = tokens.csrfToken?.trim() || null;
    }
    if (tokens.refreshCookieName !== undefined) {
      this.refreshCookieName = tokens.refreshCookieName?.trim() || null;
    }
    this.updatedAt = new Date().toISOString();
    return this.getStatus();
  }

  clearSession(): SessionStatus {
    this.accessToken = null;
    this.refreshToken = null;
    this.csrfToken = null;
    this.refreshCookieName = null;
    this.updatedAt = null;
    return this.getStatus();
  }

  getAccessToken(): string | undefined {
    if (!this.enabled) return undefined;
    return this.accessToken ?? (config.defaultAccessToken || undefined);
  }

  getRefreshToken(): string | undefined {
    if (!this.enabled) return undefined;
    return this.refreshToken ?? (config.defaultRefreshToken || undefined);
  }

  getCsrfToken(): string | undefined {
    if (!this.enabled) return undefined;
    return this.csrfToken ?? undefined;
  }

  getRefreshCookieName(): string | undefined {
    if (!this.enabled) return undefined;
    return this.refreshCookieName ?? undefined;
  }

  getStatus(): SessionStatus {
    if (!this.enabled) {
      return {
        enabled: false,
        has_access_token: false,
        has_refresh_token: false,
        has_csrf_token: false,
        source: "disabled",
        updated_at: null,
      };
    }
    const hasMemory = Boolean(this.accessToken || this.refreshToken);
    const hasEnv = Boolean(config.defaultAccessToken || config.defaultRefreshToken);
    return {
      enabled: true,
      has_access_token: Boolean(this.getAccessToken()),
      has_refresh_token: Boolean(this.getRefreshToken()),
      has_csrf_token: Boolean(this.csrfToken),
      source: hasMemory ? "memory" : hasEnv ? "env" : "none",
      updated_at: this.updatedAt,
    };
  }

  /**
   * Ensures concurrent callers share a single in-flight refresh promise.
   */
  async refreshWithLock(refresher: () => Promise<string | null>): Promise<string | null> {
    if (this.refreshInFlight) {
      return this.refreshInFlight;
    }

    const promise = (async () => {
      try {
        return await refresher();
      } finally {
        this.refreshInFlight = null;
      }
    })();

    this.refreshInFlight = promise;
    return promise;
  }
}

export const sessionManager = new SessionManager();
