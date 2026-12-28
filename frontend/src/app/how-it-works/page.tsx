"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";

export default function HowItWorksPage() {
  const { user } = useAuth();
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">A connected workflow</p><h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">From academic setup to published results.</h1><p className="mt-4 text-sm leading-6 text-slate-500">The structure you create is used across classrooms, exams and student services.</p><img src="/oshitech/21-how-it-works.svg" alt="" aria-hidden="true" width={800} height={600} className="mx-auto mt-6 h-48 w-auto sm:h-60" /></div><div className="mt-7 grid gap-3 md:grid-cols-4">{[["01", "Set up academics", "Create the year, courses, subjects and classrooms.", "bg-indigo-50 text-indigo-700"], ["02", "Add your people", "Create teacher and student profiles, then assign teaching responsibilities.", "bg-emerald-50 text-emerald-700"], ["03", "Plan examinations", "Create exams, add subject schedules and generate admit cards.", "bg-sky-50 text-sky-700"], ["04", "Enter & publish results", "Record marks, review results and publish them when ready.", "bg-amber-50 text-amber-700"]].map(([n, t, d, tone], i) => <div key={n} className="public-info-card [--card-start:163] relative rounded-2xl border border-slate-200 p-5"><div className="flex items-center gap-3"><span className={`grid h-9 w-9 place-items-center rounded-full text-xs font-semibold ${tone}`}>{n}</span>{i < 3 && <span className="hidden flex-1 border-t border-dashed border-slate-300 md:block" />}</div><h3 className="mt-5 text-sm font-semibold text-slate-900">{t}</h3><p className="mt-2 text-xs leading-5 text-slate-500">{d}</p></div>)}</div></div></section>

    <section className="bg-[#f8f9fc] px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">The platform</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">The everyday work of a school, connected.</h2><p className="mt-4 text-sm leading-6 text-slate-500 sm:text-base">A clear structure for academic records and exams, with each person working from their own portal.</p></div><div className="mt-7 flex flex-wrap justify-center gap-3"><Link href="/modules" className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-medium text-slate-700 transition hover:bg-indigo-50 hover:text-indigo-700">See all platform modules<Icon name="arrow" size={16} /></Link></div></div></section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
