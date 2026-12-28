import type { ReactNode } from "react";
import Icon from "@/components/Icon";

export type ReadinessCheck = { key: string; label: string; ok: boolean; detail: string; waiting?: boolean };
export type Readiness = {
  exam_id: string; code?: string; title?: string; server_time: string; can_start: boolean; checks: ReadinessCheck[];
  stage?: "ready" | "upcoming" | "over" | "blocked"; starts_at?: string | null;
};

const ist = (iso: string, withYear = true) => new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", ...(withYear ? { year: "numeric" } : {}), hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" });

/** Days left until the exam opens, counted on IST calendar days. */
export function daysUntil(startsAt: string, now: string) {
  const day = (iso: string) => new Date(new Date(iso).toLocaleString("en-US", { timeZone: "Asia/Kolkata" }).split(",")[0]).getTime();
  return Math.round((day(startsAt) - day(now)) / 86_400_000);
}

/** Can candidates start? Green = open now; blue = everything set, waiting for exam day;
 *  red only for something the exam cell must fix (or the window already closed). */
export default function StreReadinessPanel({ r, subtitle, action }: { r: Readiness; subtitle?: string; action?: ReactNode }) {
  const stage = r.stage ?? (r.can_start ? "ready" : "blocked");
  const tone = { ready: ["border-emerald-200", "bg-emerald-50", "bg-emerald-600", "text-emerald-900"], upcoming: ["border-indigo-200", "bg-indigo-50", "bg-indigo-600", "text-indigo-900"], over: ["border-slate-200", "bg-slate-50", "bg-slate-500", "text-slate-900"], blocked: ["border-rose-200", "bg-rose-50", "bg-rose-600", "text-rose-900"] }[stage];
  const left = r.starts_at ? daysUntil(r.starts_at, r.server_time) : null;
  const title = stage === "ready" ? "Candidates can start the online exam now"
    : stage === "upcoming" ? `Exam is scheduled: opens ${r.starts_at ? ist(r.starts_at) : ""}${left && left > 0 ? ` (in ${left} day${left === 1 ? "" : "s"})` : " (today)"}`
    : stage === "over" ? "Today's exam window is over"
    : "Candidates cannot start: fix the item marked in red";
  const note = stage === "upcoming" ? "Everything is set. Candidates can start automatically on the exam day inside the window. Nothing to fix." : "";
  return <section className={`overflow-hidden rounded-2xl border bg-white shadow-sm ${tone[0]}`}>
    <div className={`flex flex-wrap items-center gap-3 px-4 py-3 ${tone[1]}`}>
      <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl text-white ${tone[2]}`}><Icon name={stage === "ready" ? "check" : stage === "blocked" ? "close" : "clock"} size={18} /></span>
      <div className="mr-auto min-w-0">
        <p className={`text-sm font-semibold ${tone[3]}`}>{title}</p>
        <p className="text-xs text-slate-600">{subtitle ? `${subtitle} · ` : ""}Server time {ist(r.server_time)} IST{note ? ` · ${note}` : ""}</p>
      </div>
      {stage === "blocked" && action}
    </div>
    <ul className="grid gap-px bg-slate-100 sm:grid-cols-2">{r.checks.map((c) => {
      const look = c.ok ? ["bg-emerald-100 text-emerald-700", "text-slate-800", "check"] : c.waiting ? ["bg-indigo-100 text-indigo-700", "text-slate-800", "clock"] : ["bg-rose-100 text-rose-700", "text-rose-800", "close"];
      return <li key={c.key} className="flex items-start gap-2.5 bg-white px-4 py-3">
        <span className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full ${look[0]}`}><Icon name={look[2] as "check"} size={12} /></span>
        <span className="min-w-0"><b className={`block text-sm font-semibold ${look[1]}`}>{c.label}{c.waiting ? " (on exam day)" : ""}</b><span className="block text-xs leading-5 text-slate-500">{c.detail}</span></span>
      </li>;
    })}</ul>
  </section>;
}
