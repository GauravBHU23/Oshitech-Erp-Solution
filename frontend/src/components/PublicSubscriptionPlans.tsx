"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { confirmSubscriptionReturn, openSubscriptionCheckout } from "@/lib/stre";
import PasswordInput from "@/components/PasswordInput";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";

type Plan = { code: string; name: string; amount: string; term: string; modules: string[] };

const LABELS: Record<string, string> = { core: "Core workspace", people: "People & accounts", academics: "Academics", attendance: "Attendance", notices: "Notice board", timetable: "Timetable", homework: "Homework", exams: "Exams & results", fees: "Fees", library: "Library", id_cards: "ID cards", imports: "Bulk imports", promotion: "Promotion tools", analytics: "Advanced analytics" };
const PLAN_META: Record<string, { eyebrow: string; description: string; icon: string }> = {
  basic: { eyebrow: "Start simple", description: "Everything a growing school needs to run daily academics with clarity.", icon: "◒" },
  standard: { eyebrow: "Most chosen", description: "The complete school operating workspace, including exams, fees and library.", icon: "✦" },
  premium: { eyebrow: "For ambitious schools", description: "Advanced tools for schools ready to connect every workflow and scale confidently.", icon: "◆" },
};

export default function PublicSubscriptionPlans() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [selected, setSelected] = useState<Plan | null>(null);
  const [form, setForm] = useState({ school_name: "", school_code: "", admin_name: "", email: "", phone: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const [notice, setNotice] = useState("");
  useEffect(() => {
    void confirmSubscriptionReturn((path) => api<{ status: string }>(path)).then((state) => {
      if (state === "active") setNotice("Payment received. Your school is ready: sign in with the admin email and password you created.");
      else if (state === "failed" || state === "cancelled") setError("The payment or Autopay mandate was not completed. Please try again.");
      else if (state) setNotice("We are confirming your payment. Your admin account activates once it is confirmed; try signing in after a minute.");
    });
  }, []);
  useEffect(() => { api<{ plans: Plan[] }>("/subscriptions/catalog/").then((data) => setPlans(data.plans)).catch(() => setError("Could not load plans. Please refresh and try again.")); }, []);
  const set = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));
  const startCheckout = async (event: React.FormEvent) => {
    event.preventDefault(); if (!selected) return; setBusy(true); setError("");
    try {
      const checkout = await api<Parameters<typeof openSubscriptionCheckout>[0]>("/subscriptions/public-checkout/", { method: "POST", body: { ...form, plan: selected.code } });
      await openSubscriptionCheckout(checkout);
    } catch (reason) { setError(reason instanceof ApiError ? reason.message : reason instanceof Error ? reason.message : "Could not start checkout."); }
    finally { setBusy(false); }
  };

  return <><SiteHeader /><main className="public-plans-page min-h-[70vh] overflow-hidden bg-[radial-gradient(circle_at_top,#eef2ff_0%,#f8fafc_38%,#eef2f7_100%)] px-4 py-8 text-slate-900 sm:px-8 sm:py-12 lg:py-16">
    <div className="mx-auto max-w-7xl">
      <div className="mx-auto max-w-3xl text-center"><span className="inline-flex items-center gap-2 rounded-full border border-indigo-100 bg-white/80 px-4 py-2 text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600 shadow-sm"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />Oshitech ERP · plans</span><h1 className="mt-5 text-4xl font-semibold tracking-[-.04em] text-slate-950 sm:text-6xl">A better school day starts with the right plan.</h1><p className="mx-auto mt-5 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">One connected workspace for academics, people, exams and school operations. Choose a plan today and grow into the next one when you are ready.</p><div className="mt-6 flex flex-wrap justify-center gap-2 text-xs font-medium text-slate-500"><span className="rounded-full bg-white/80 px-3 py-1.5 shadow-sm">Secure online checkout</span><span className="rounded-full bg-white/80 px-3 py-1.5 shadow-sm">Instant activation</span><span className="rounded-full bg-white/80 px-3 py-1.5 shadow-sm">3-day grace period</span></div></div>
      {notice && <p role="status" className="mx-auto mt-8 max-w-2xl rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800 shadow-sm">{notice}</p>}
      {error && !selected && <p role="alert" className="mx-auto mt-8 max-w-2xl rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 shadow-sm">{error}</p>}
      <div className="mx-auto mt-12 grid max-w-6xl items-stretch gap-5 lg:grid-cols-3 lg:gap-6">{plans.map((plan) => { const meta = PLAN_META[plan.code] || PLAN_META.basic; const premium = plan.code === "premium"; const popular = plan.code === "standard"; return <article key={plan.code} className={`plan-card ${premium ? "plan-card-premium" : ""} relative flex min-h-[470px] flex-col overflow-hidden rounded-[1.6rem] border p-5 shadow-xl transition duration-300 hover:-translate-y-1 sm:p-6 ${premium ? "border-indigo-300/60 bg-gradient-to-br from-[#17203f] via-[#242b70] to-[#4c1d95] text-white shadow-indigo-300/40 lg:scale-[1.015]" : popular ? "border-indigo-300 bg-white shadow-indigo-100/80 ring-1 ring-indigo-100" : "border-white/80 bg-white/90 shadow-slate-200/80"}`}>
          {premium && <div className="pointer-events-none absolute -right-24 -top-24 h-56 w-56 rounded-full bg-indigo-300/25 blur-3xl" />}
          {popular && <div className="absolute right-5 top-5 rounded-full bg-indigo-600 px-3 py-1.5 text-[10px] font-bold uppercase tracking-[.14em] text-white shadow-lg shadow-indigo-200">Most popular</div>}
          <div className="relative"><div className={`grid h-12 w-12 place-items-center rounded-2xl text-xl font-semibold ${premium ? "bg-white/12 text-amber-300 ring-1 ring-white/15" : popular ? "bg-indigo-600 text-white shadow-lg shadow-indigo-200" : "bg-slate-100 text-indigo-700"}`}>{meta.icon}</div><p className={`mt-6 text-[11px] font-bold uppercase tracking-[.2em] ${premium ? "text-indigo-200" : "text-indigo-600"}`}>{meta.eyebrow}</p><h2 className={`mt-2 text-2xl font-semibold ${premium ? "text-white" : "text-slate-950"}`}>{plan.name}</h2><p className={`mt-2 min-h-[48px] text-sm leading-6 ${premium ? "text-indigo-100" : "text-slate-500"}`}>{meta.description}</p></div>
          <div className={`relative mt-7 border-y py-5 ${premium ? "border-white/15" : "border-slate-100"}`}><div className="flex items-end gap-2"><span className={`text-4xl font-semibold tracking-tight ${premium ? "text-white" : "text-slate-950"}`}>₹{Number(plan.amount).toLocaleString("en-IN")}</span><span className={`pb-1 text-xs ${premium ? "text-indigo-200" : "text-slate-500"}`}>/ {plan.term}</span></div></div>
          <div className="relative mt-6 flex-1"><p className={`text-[11px] font-bold uppercase tracking-[.16em] ${premium ? "text-indigo-200" : "text-slate-400"}`}>Includes</p><ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-1">{plan.modules.map((module) => <li key={module} className={`flex items-center gap-2 text-sm ${premium ? "text-white/90" : "text-slate-600"}`}><span className={`grid h-5 w-5 shrink-0 place-items-center rounded-full text-[11px] ${premium ? "bg-emerald-400/20 text-emerald-300" : "bg-emerald-50 text-emerald-600"}`}>✓</span>{LABELS[module] || module}</li>)}</ul></div>
          <button type="button" onClick={() => { setSelected(plan); setError(""); }} className={`relative mt-8 inline-flex min-h-12 w-full items-center justify-center rounded-xl px-4 py-3 text-sm font-bold shadow-lg transition hover:-translate-y-0.5 ${premium ? "bg-white text-indigo-800 shadow-indigo-950/20 hover:bg-indigo-50" : popular ? "bg-indigo-600 text-white shadow-indigo-200 hover:bg-indigo-700" : "bg-slate-950 text-white shadow-slate-300 hover:bg-indigo-700"}`}>Start with {plan.name}<span className="ml-2 text-lg leading-none">→</span></button>
        </article>; })}</div>
      <p className="mx-auto mt-9 max-w-2xl text-center text-xs leading-6 text-slate-500">After payment confirmation, your school admin login is activated automatically. You can renew or upgrade from Plans & Billing at any time.</p>
    </div>
    {selected && <div className="fixed inset-0 z-[100] grid place-items-center bg-slate-950/55 p-4 backdrop-blur-sm" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !busy) setSelected(null); }}><form onSubmit={startCheckout} className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-3xl bg-white p-6 text-slate-900 shadow-2xl sm:p-8"><div className="flex items-start justify-between gap-4"><div><p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">{selected.name} · ₹{Number(selected.amount).toLocaleString("en-IN")}</p><h2 className="mt-2 text-2xl font-semibold">Set up your school</h2><p className="mt-2 text-sm text-slate-500">Your admin account will activate after the payment is confirmed.</p></div><button type="button" disabled={busy} onClick={() => setSelected(null)} aria-label="Close setup form" className="grid h-10 w-10 place-items-center rounded-full border border-slate-200 text-slate-600">×</button></div>{error && <p role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}<div className="mt-6 grid gap-4 sm:grid-cols-2"><label className="text-sm font-medium text-slate-700 sm:col-span-2">School name<input className="input mt-1.5" required value={form.school_name} onChange={(e) => set("school_name", e.target.value)} /></label><label className="text-sm font-medium text-slate-700">School code<input className="input mt-1.5 uppercase" required pattern="[A-Za-z0-9-]{3,20}" value={form.school_code} onChange={(e) => set("school_code", e.target.value.toUpperCase())} placeholder="ABC-SCHOOL" /></label><label className="text-sm font-medium text-slate-700">Admin name<input className="input mt-1.5" required value={form.admin_name} onChange={(e) => set("admin_name", e.target.value)} /></label><label className="text-sm font-medium text-slate-700">Admin email<input className="input mt-1.5" type="email" required value={form.email} onChange={(e) => set("email", e.target.value)} /></label><label className="text-sm font-medium text-slate-700">Mobile number<input className="input mt-1.5" type="tel" required inputMode="tel" value={form.phone} onChange={(e) => set("phone", e.target.value)} placeholder="9876543210" /></label><label className="text-sm font-medium text-slate-700 sm:col-span-2">Create password<span className="block mt-1.5"><PasswordInput className="input" required minLength={10} value={form.password} onChange={(e) => set("password", e.target.value)} /></span></label></div><button type="submit" disabled={busy} className="btn-primary mt-6 w-full">{busy ? "Opening secure checkout…" : "Continue to payment"}</button></form></div>}
  </main><MarketingFooter /></>;
}
