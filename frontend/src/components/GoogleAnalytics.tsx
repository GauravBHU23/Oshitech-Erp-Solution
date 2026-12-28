"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

/** GA4 Measurement ID (G-…). Unset means analytics is completely off. */
export const GA_ID = process.env.NEXT_PUBLIC_GA_ID?.trim() || "";
const CONSENT_KEY = "oshitech-analytics-consent";

// Analytics runs only on public marketing pages — never on login, portal, candidate or exam pages.
const PUBLIC_PATHS = ["/", "/about", "/contact", "/custom-erp", "/demo", "/download", "/education-erp", "/how-it-works",
  "/modules", "/plans", "/portals", "/privacy", "/security", "/terms", "/web-team", "/students", "/teachers", "/notices",
  "/stre", "/stre/about"];

export function isTrackedPath(pathname: string) {
  const path = pathname.replace(/\/+$/, "") || "/";
  return PUBLIC_PATHS.some((p) => path === p || (p !== "/" && p !== "/stre" && path.startsWith(`${p}/`)));
}

type GtagWindow = Window & { dataLayer?: unknown[]; gtag?: (...args: unknown[]) => void } & Record<string, unknown>;

function setTrackingAllowed(url: string | URL | null | undefined) {
  const path = url ? new URL(String(url), window.location.href).pathname : window.location.pathname;
  (window as unknown as GtagWindow)[`ga-disable-${GA_ID}`] = !isTrackedPath(path);
}

let started = false;
function startAnalytics() {
  if (started || !GA_ID) return;
  started = true;
  const w = window as unknown as GtagWindow;
  // Decide before GA sees a navigation, so a move to a private page never sends a hit.
  setTrackingAllowed(null);
  for (const name of ["pushState", "replaceState"] as const) {
    const original = history[name].bind(history);
    history[name] = (data: unknown, unused: string, url?: string | URL | null) => { setTrackingAllowed(url ?? null); return original(data, unused, url); };
  }
  window.addEventListener("popstate", () => setTrackingAllowed(null));
  w.dataLayer = w.dataLayer || [];
  w.gtag = function gtag() { w.dataLayer!.push(arguments); };
  w.gtag("js", new Date());
  w.gtag("config", GA_ID);
  const script = document.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(GA_ID)}`;
  document.head.appendChild(script);
}

/** Asks once on a public page; loads Google Analytics only after "Accept". */
export default function GoogleAnalytics() {
  const pathname = usePathname() || "/";
  const [ask, setAsk] = useState(false);
  useEffect(() => {
    if (!GA_ID || !isTrackedPath(pathname)) { setAsk(false); return; }
    let choice: string | null = null;
    try { choice = localStorage.getItem(CONSENT_KEY); } catch { /* storage blocked: treat as not asked */ }
    // The Google script is fetched only once the visitor is on a public page.
    if (choice === "granted") startAnalytics();
    else if (choice !== "denied") setAsk(true);
  }, [pathname]);
  if (!ask) return null;
  const decide = (value: "granted" | "denied") => {
    try { localStorage.setItem(CONSENT_KEY, value); } catch { /* ignore */ }
    if (value === "granted") startAnalytics();
    setAsk(false);
  };
  return (
    <div role="dialog" aria-label="Analytics cookies" className="fixed inset-x-3 bottom-3 z-[80] mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-700 shadow-2xl sm:p-5">
      <p>We would like to use Google Analytics cookies to count visits to our public pages, so we can improve the website. It is never used on login, portal or exam pages. <Link href="/privacy#cookies" className="font-semibold text-indigo-700 underline">Privacy policy</Link></p>
      <div className="mt-3 flex justify-end gap-2">
        <button type="button" className="btn-ghost !py-2" onClick={() => decide("denied")}>Decline</button>
        <button type="button" className="btn-primary !py-2" onClick={() => decide("granted")}>Accept</button>
      </div>
    </div>
  );
}
