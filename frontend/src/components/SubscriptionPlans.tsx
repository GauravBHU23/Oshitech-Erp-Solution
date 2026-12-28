"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { confirmSubscriptionReturn, openSubscriptionCheckout } from "@/lib/stre";
import { useAuth } from "@/lib/auth";

type Plan = { code: string; name: string; amount: string; term: string; modules: string[] };
type Current = { subscription: { plan: string; status: string; expires_at: string | null; grace_until: string | null } | null; legacy_plan?: string | null };

const LABELS: Record<string, string> = { core: "Core workspace", people: "People & accounts", academics: "Academics", attendance: "Attendance", notices: "Notice board", timetable: "Timetable", homework: "Homework", exams: "Exams & results", fees: "Fees", library: "Library", id_cards: "ID cards", imports: "Bulk imports", promotion: "Promotion tools", analytics: "Advanced analytics" };

export default function SubscriptionPlans() {
  const { user } = useAuth();
  const [plans, setPlans] = useState<Plan[]>([]);
  const [current, setCurrent] = useState<Current | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    void confirmSubscriptionReturn((path) => api<{ status: string }>(path)).then((state) => {
      if (state === "active") { setNotice("Payment received. Your plan is active now."); void api<Current>("/subscriptions/me/").then(setCurrent).catch(() => {}); }
      else if (state === "failed" || state === "cancelled") setError("The payment or Autopay mandate was not completed. No plan was changed. Please try again.");
      else if (state) setNotice("We are confirming your payment. This page will show your plan once it is confirmed; you can refresh in a minute.");
    });
    Promise.all([api<{ plans: Plan[] }>("/subscriptions/catalog/"), api<Current>("/subscriptions/me/")])
      .then(([catalog, subscription]) => { setPlans(catalog.plans); setCurrent(subscription); })
      .catch((reason) => setError(reason instanceof ApiError ? reason.message : "Could not load subscription plans."));
  }, []);

  const startCheckout = async (plan: Plan) => {
    setBusy(plan.code); setError("");
    try {
      const checkout = await api<Parameters<typeof openSubscriptionCheckout>[0]>("/subscriptions/checkout/", { method: "POST", body: { plan: plan.code } });
      await openSubscriptionCheckout(checkout);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : reason instanceof Error ? reason.message : "Could not start checkout.");
    } finally { setBusy(""); }
  };

  if (user?.role !== "school_admin" && user?.role !== "super_admin") return <section className="rounded-2xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">Subscription plans can be managed by a School Admin.</section>;
  return <div className="mx-auto max-w-7xl space-y-6">
    <section className="light-hero relative overflow-hidden rounded-3xl bg-[#18243b] px-6 py-8 text-white shadow-xl sm:px-9 sm:py-10"><div className="absolute -right-16 -top-24 h-72 w-72 rounded-full bg-indigo-500/25 blur-3xl" /><p className="relative text-xs font-semibold uppercase tracking-[.18em] text-indigo-200">Plans & billing</p><h1 className="relative mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Choose the workspace that fits your school.</h1><p className="relative mt-3 max-w-2xl text-sm leading-6 text-slate-300">Secure online checkout activates your selected modules after payment confirmation, and auto-pay renews the plan each term.</p></section>
    {current?.subscription && <section className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-900"><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="font-semibold">{current.subscription.plan[0].toUpperCase() + current.subscription.plan.slice(1)} plan · {current.subscription.status}</p><p className="mt-1 text-xs">Expires {current.subscription.expires_at ? new Date(current.subscription.expires_at).toLocaleDateString("en-IN") : "—"}{current.subscription.grace_until ? ` · grace until ${new Date(current.subscription.grace_until).toLocaleDateString("en-IN")}` : ""}</p></div><span className="rounded-full bg-white/70 px-3 py-1 text-xs font-semibold">Active access</span></div></section>}
    {notice && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{notice}</p>}
    {error && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">{error}</p>}
    <div className="grid gap-5 lg:grid-cols-3">{plans.map((plan) => <article key={plan.code} className={`relative flex flex-col rounded-2xl border bg-white p-6 shadow-sm ${plan.code === "standard" ? "border-indigo-300 shadow-indigo-100" : "border-slate-200"}`}><div className="flex items-start justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">{plan.name}</p><p className="mt-3 text-3xl font-semibold tracking-tight text-slate-900">₹{Number(plan.amount).toLocaleString("en-IN")}</p><p className="mt-1 text-sm text-slate-500">per {plan.term}</p></div>{plan.code === "standard" && <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-indigo-700">Popular</span>}</div><ul className="mt-6 flex-1 space-y-2.5 text-sm text-slate-600">{plan.modules.map((module) => <li key={module} className="flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />{LABELS[module] || module}</li>)}</ul><button type="button" disabled={!!busy} onClick={() => void startCheckout(plan)} className="btn-primary mt-7 w-full">{busy === plan.code ? "Opening checkout…" : current?.subscription?.plan === plan.code ? "Renew this plan" : `Choose ${plan.name}`}</button></article>)}</div>
    <p className="text-center text-xs leading-5 text-slate-500">Payment confirmation is verified on our server with the payment gateway. A 3-day grace period follows expiry; expired plans become read-only until renewed.</p>
  </div>;
}
