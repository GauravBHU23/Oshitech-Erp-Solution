"use client";
import { useEffect, useId, useRef, useState } from "react";

const SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY || "";
const SCRIPT_SRC = "https://challenges.cloudflare.com/turnstile/v0/api.js";

declare global {
  interface Window {
    turnstile?: {
      render: (container: string | HTMLElement, options: Record<string, unknown>) => string;
      reset: (widgetId?: string) => void;
      remove: (widgetId?: string) => void;
    };
    __turnstileLoad?: Promise<void>;
  }
}

function loadTurnstileScript(): Promise<void> {
  if (window.turnstile) return Promise.resolve();
  if (window.__turnstileLoad) return window.__turnstileLoad;
  window.__turnstileLoad = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    const fail = () => {
      clearTimeout(timer);
      script.remove();
      window.__turnstileLoad = undefined;
      reject(new Error("Verification could not load. Check your connection and retry."));
    };
    const timer = window.setTimeout(fail, 15000);
    script.onload = () => {
      clearTimeout(timer);
      if (window.turnstile) resolve();
      else fail();
    };
    script.onerror = fail;
    document.head.appendChild(script);
  });
  return window.__turnstileLoad;
}

/** Cloudflare Turnstile ("I'm not a robot" check). `reloadKey` badalne par widget reset ho jata hai. */
export default function TurnstileWidget({ token, onChange, reloadKey = 0, error }: { token: string; onChange: (token: string) => void; reloadKey?: number; error?: string }) {
  const containerId = useId().replace(/[:]/g, "");
  const widgetIdRef = useRef<string | undefined>(undefined);
  const [verificationError, setVerificationError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const onToken = useRef(onChange);
  useEffect(() => { onToken.current = onChange; }, [onChange]);

  useEffect(() => {
    if (!SITE_KEY) {
      onToken.current("");
      return;
    }
    let cancelled = false;
    loadTurnstileScript()
      .then(() => {
        // React Strict Mode runs effects twice in dev; if cleanup already fired before
        // the script finished loading, skip rendering a widget nothing will remove.
        if (cancelled || !window.turnstile) return;
        const id = window.turnstile.render(`#${containerId}`, {
          sitekey: SITE_KEY,
          callback: (t: string) => { if (!cancelled) { setVerificationError(""); onToken.current(t); } },
          "expired-callback": () => { if (!cancelled) { setVerificationError("Verification expired."); onToken.current(""); } },
          "error-callback": (code: string) => {
            if (cancelled) return true;
            setVerificationError(`Verification failed${code ? ` (code ${code})` : ""}.`);
            onToken.current("");
            return true;
          },
        });
        if (cancelled) {
          window.turnstile.remove(id);
        } else {
          widgetIdRef.current = id;
        }
      })
      .catch(() => {
        if (!cancelled) {
          onToken.current("");
          setVerificationError("Verification could not load. Check your connection.");
        }
      });
    return () => {
      cancelled = true;
      if (widgetIdRef.current) {
        window.turnstile?.remove(widgetIdRef.current);
        widgetIdRef.current = undefined;
      }
    };
  }, [attempt, containerId]);

  useEffect(() => {
    if (reloadKey && widgetIdRef.current) {
      setVerificationError("");
      onToken.current(""); // a Turnstile token works once; never resend the old one after a reset
      window.turnstile?.reset(widgetIdRef.current);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reloadKey]);

  return (
    <div className={`text-xs font-semibold text-slate-800 ${error ? "has-error" : ""}`}>
      <span className="block">Security check<span className="text-red-500"> *</span> <span className="font-normal text-slate-500">— I'm not a robot</span></span>
      {SITE_KEY ? <div id={containerId} className="mt-1.5" /> : <span role="alert" className="mt-1 block text-[11px] font-medium text-red-600">Security check is unavailable. Please contact the school administrator.</span>}
      {verificationError && <div role="alert" className="mt-2 text-xs font-medium text-red-600">
        {verificationError} <button type="button" className="font-semibold underline" onClick={() => {
          setVerificationError("");
          onToken.current("");
          setAttempt(n => n + 1);
        }}>Retry verification</button>
      </div>}
      {error && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{error}</span>}
    </div>
  );
}
