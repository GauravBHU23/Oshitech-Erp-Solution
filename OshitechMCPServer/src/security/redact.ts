import { createHash } from "node:crypto";

/**
 * Deterministic short SHA-256 tag so callers can correlate identical values
 * without ever exposing raw sensitive data in API responses or logs.
 */
export function hashValue(raw: string): string {
  const digest = createHash("sha256").update(raw, "utf8").digest("hex").slice(0, 12);
  return `[sha256:${digest}]`;
}

// Keys that must ALWAYS be hashed in both /ui/api/* and /mcp responses.
const ALWAYS_SENSITIVE_KEY_RE =
  /^(?:password|password_hash|new_password|current_password|secret|client_secret|api_key|mcp_api_key|x_mcp_api_key|private_key|webhook_secret|secret_key|salt|totp_secret|mfa_secret|recovery_codes?|aadhaar|aadhaar_no|aadhaar_number|aadhaar_encrypted|sensitive_id|pan|pan_no|pan_number|bank_account|account_number|ifsc|card_number|cvv|pin|otp|code_verifier|code_challenge|authorization|cookie|set_cookie|set-cookie|csrf|csrftoken|csrf_token|x_csrftoken|x-csrftoken|turnstile_token|captcha_answer|answer_hash|email_password|smtp_password|access_token_hash|refresh_token_hash|token_hash)$/i;

// Additional token/session keys ALWAYS hashed on browser-facing /ui/api/* responses.
const UI_EXTRA_SENSITIVE_KEY_RE =
  /^(?:access|refresh|access_token|refresh_token|tokens|id_token|sid|session_id|jwt|bearer|challenge_id|url|base_url|baseUrl|endpoint)$/i;

// Inline secret/token patterns scrubbed inside free-text strings.
const JWT_RE = /\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b/g;
const OSH_TOKEN_RE = /\bosh_(?:at|rt|code)_[A-Za-z0-9_-]{12,}\b/g;
const BEARER_RE = /\bBearer\s+[A-Za-z0-9._~+/=-]{12,}\b/gi;

export interface RedactOptions {
  /** Include session/token/URL keys (always true for browser-facing /ui/api/* responses). */
  strictUi?: boolean;
  /** Maximum recursion depth to guard against cyclic/pathological payloads. */
  maxDepth?: number;
}

function scrubString(value: string, strictUi: boolean): string {
  let out = value;
  if (strictUi) {
    out = out.replace(JWT_RE, (m) => hashValue(m));
    out = out.replace(OSH_TOKEN_RE, (m) => hashValue(m));
    out = out.replace(BEARER_RE, (m) => `Bearer ${hashValue(m)}`);
  } else {
    // Still scrub Oshitech internal OAuth tokens & Bearer strings in error text.
    out = out.replace(OSH_TOKEN_RE, (m) => hashValue(m));
  }
  return out;
}

function hashUnknown(value: unknown): string {
  if (typeof value === "string") return hashValue(value);
  try {
    return hashValue(JSON.stringify(value));
  } catch {
    return "[sha256:redacted]";
  }
}

export function redactSensitiveData(value: unknown, options: RedactOptions = {}, depth = 0): unknown {
  const strictUi = Boolean(options.strictUi);
  const maxDepth = options.maxDepth ?? 12;

  if (depth > maxDepth) {
    return "[truncated]";
  }

  if (value === null || value === undefined || typeof value === "number" || typeof value === "boolean") {
    return value;
  }

  if (typeof value === "string") {
    return scrubString(value, strictUi);
  }

  if (Array.isArray(value)) {
    return value.map((item) => redactSensitiveData(item, options, depth + 1));
  }

  if (typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [key, val] of Object.entries(value as Record<string, unknown>)) {
      const normalized = key.trim();
      const isSensitive =
        ALWAYS_SENSITIVE_KEY_RE.test(normalized) ||
        (strictUi && UI_EXTRA_SENSITIVE_KEY_RE.test(normalized));

      if (isSensitive) {
        if (val === null || val === undefined || val === "") {
          out[key] = val;
        } else {
          out[key] = hashUnknown(val);
        }
      } else {
        out[key] = redactSensitiveData(val, options, depth + 1);
      }
    }
    return out;
  }

  return String(value);
}
