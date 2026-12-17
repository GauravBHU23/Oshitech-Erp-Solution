"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import Icon from "@/components/Icon";

type Plan = { code: string; name: string; amount: string; term: string; modules: string[] };

const PLAN_TONE: Record<string, string> = { basic: "border-slate-200 bg-white", standard: "border-indigo-300 bg-white ring-1 ring-indigo-100", premium: "border-indigo-300/60 bg-gradient-to-br from-[#17203f] via-[#242b70] to-[#4c1d95] text-white" };

/** Home page ka chhota pricing preview; pura /plans par hai. */
export default function PublicPricingPreview() {
  const [plans, setPlans] = useState<Plan[] | null>(null);

  useEffect(() => {
    api<{ plans: Plan[] }>("/subscriptions/catalog/").then((data) => setPlans(data.plans)).catch(() => setPlans([]));
  }, []);

  return (
    <section className="px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Pricing</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">A plan for every school.</h2>
          </div>
          <Link href="/plans" className="inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:text-indigo-800">See full pricing<Icon name="arrow" size={15} /></Link>
        </div>
        {!plans && <div className="mt-6 grid gap-4 sm:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="h-40 animate-pulse rounded-2xl bg-slate-100" />)}</div>}
        {plans && plans.length === 0 && <p className="mt-6 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Pricing is temporarily unavailable. <Link href="/plans" className="font-semibold underline underline-offset-2">View plans</Link></p>}
        {plans && plans.length > 0 && (
          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            {plans.map((plan) => {
              const premium = plan.code === "premium";
              const popular = plan.code === "standard";
              return (
                <Link key={plan.code} href="/plans" className={`group relative flex flex-col rounded-2xl border p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md ${PLAN_TONE[plan.code] ?? PLAN_TONE.basic}`}>
                  {popular && <span className="absolute right-4 top-4 rounded-full bg-indigo-600 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-white">Popular</span>}
                  <p className={`text-sm font-semibold ${premium ? "text-white" : "text-slate-900"}`}>{plan.name}</p>
                  <div className="mt-3 flex items-end gap-1.5">
                    <span className={`text-3xl font-semibold tracking-tight ${premium ? "text-white" : "text-slate-900"}`}>₹{Number(plan.amount).toLocaleString("en-IN")}</span>
                    <span className={`pb-1 text-xs ${premium ? "text-indigo-200" : "text-slate-500"}`}>/ {plan.term}</span>
                  </div>
                  <span className={`mt-4 inline-flex items-center gap-1.5 text-sm font-semibold ${premium ? "text-indigo-100" : "text-indigo-700"}`}>View details<Icon name="arrow" size={14} className="transition group-hover:translate-x-0.5" /></span>
                </Link>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
