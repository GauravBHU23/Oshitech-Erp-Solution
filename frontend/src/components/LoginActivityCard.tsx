"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Icon from "@/components/Icon";
import { api } from "@/lib/api";
import { LAST_SIGN_IN_KEY, type LoginRecord } from "@/lib/auth";

type Activity = { current: LoginRecord | null; previous: LoginRecord | null; recent: LoginRecord[] };

export const formatWhen = (iso: string) => new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }).format(new Date(iso));
export const deviceText = (r: LoginRecord) => [r.device, r.os, r.browser].filter((v) => v && !v.startsWith("Unknown")).join(" · ") || "Unknown device";

function Row({ label, value }: { label: string; value: string }) {
  return <div className="min-w-0"><dt className="text-[10px] font-bold uppercase tracking-[.14em] text-slate-400">{label}</dt><dd className="mt-0.5 truncate text-sm font-medium text-slate-800" title={value}>{value}</dd></div>;
}

export default function LoginActivityCard({ superAdmin = false }: { superAdmin?: boolean }) {
  const [activity, setActivity] = useState<Activity | null>(null);
  const [failed, setFailed] = useState(false);
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    api<Activity>("/auth/login-activity/", { silent: true }).then(setActivity).catch(() => setFailed(true));
    try { window.sessionStorage.removeItem(LAST_SIGN_IN_KEY); } catch { /* ignore */ }
  }, []);

  if (failed) return null;
  const previous = activity?.previous;
  const current = activity?.current;

  return <section className="login-activity rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Icon name="shield" size={18} /></span><div><h2 className="text-sm font-semibold text-slate-900">Sign-in activity</h2><p className="text-xs text-slate-500">Protected with email OTP. You get an email on every sign-in.</p></div></div>
      {superAdmin && <Link href="/manage/admin-logins" className="text-xs font-semibold text-indigo-600 hover:underline">All admin sign-ins →</Link>}
    </div>
    {!activity ? <div className="mt-4 h-16 animate-pulse rounded-xl bg-slate-100" /> : <>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4"><p className="text-xs font-semibold text-slate-500">Last signed in (before this session)</p>
          {previous ? <dl className="mt-2 grid grid-cols-2 gap-3"><Row label="When" value={formatWhen(previous.created_at)} /><Row label="Device" value={deviceText(previous)} /><Row label="IP address" value={previous.ip_address || "—"} /><Row label="Location" value={previous.location || "Not available"} /></dl> : <p className="mt-2 text-sm text-slate-600">This is your first recorded sign-in.</p>}
        </div>
        <div className="rounded-xl border border-emerald-100 bg-emerald-50/50 p-4"><p className="text-xs font-semibold text-emerald-700">This session</p>
          {current ? <dl className="mt-2 grid grid-cols-2 gap-3"><Row label="When" value={formatWhen(current.created_at)} /><Row label="Device" value={deviceText(current)} /><Row label="IP address" value={current.ip_address || "—"} /><Row label="Location" value={current.location || "Not available"} /></dl> : <p className="mt-2 text-sm text-slate-600">Sign-in details appear after your next sign-in.</p>}
        </div>
      </div>
      {activity.recent.length > 2 && <div className="mt-4">
        <button type="button" onClick={() => setShowAll((v) => !v)} className="text-xs font-semibold text-indigo-600 hover:underline">{showAll ? "Hide recent sign-ins" : `Show recent sign-ins (${activity.recent.length})`}</button>
        {showAll && <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[560px] text-left text-xs"><thead className="text-slate-500"><tr><th className="py-2 pr-3 font-semibold">When</th><th className="py-2 pr-3 font-semibold">Device</th><th className="py-2 pr-3 font-semibold">IP address</th><th className="py-2 font-semibold">Location</th></tr></thead><tbody className="divide-y divide-slate-100 text-slate-700">{activity.recent.map((r) => <tr key={r.id}><td className="py-2 pr-3 whitespace-nowrap">{formatWhen(r.created_at)}</td><td className="py-2 pr-3">{deviceText(r)}</td><td className="py-2 pr-3 font-mono">{r.ip_address || "—"}</td><td className="py-2">{r.location || "—"}</td></tr>)}</tbody></table></div>}
      </div>}
      <p className="mt-4 text-[11px] text-slate-500">Don&apos;t recognise a sign-in? <Link href="/profile" className="font-semibold text-indigo-600 hover:underline">Change your password</Link> right away.</p>
    </>}
  </section>;
}
