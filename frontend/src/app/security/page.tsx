"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";

export default function SecurityPage() {
  const { user } = useAuth();
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="bg-[#f8f9fc] px-4 py-10 text-slate-900 sm:px-8 sm:py-14"><div className="mx-auto grid max-w-7xl gap-10 lg:grid-cols-[.8fr_1.2fr] lg:items-center"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Built for responsible access</p><h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">School records stay in the right workspace.</h1><p className="mt-4 max-w-lg text-sm leading-6 text-slate-600">Oshitech keeps portal access tied to each person&apos;s role and school. Student and teacher applications are reviewed by the school admin; profiles stay inactive until approved and placed.</p><Link href={user ? "/dashboard" : "/login"} className="mt-6 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700">{user ? "Open your workspace" : "Choose your portal"}<Icon name="arrow" size={16} /></Link><img src="/oshitech/22-security.svg" alt="" aria-hidden="true" width={800} height={600} className="mt-8 hidden h-56 w-auto lg:block" /></div><div className="grid gap-3 sm:grid-cols-2">{[["shield", "School scoped records", "School data is separated so each school works inside its own workspace.", "bg-indigo-100 text-indigo-700"], ["lock", "Protected sign in", "Secure session cookies and request protection help safeguard portal access.", "bg-emerald-100 text-emerald-700"], ["users", "Role based access", "Admin, teacher, student and exam controller have separate views and permissions.", "bg-sky-100 text-sky-700"], ["chart", "Change history", "Important record changes and exam result actions are recorded for review.", "bg-amber-100 text-amber-700"]].map(([icon, title, body, tone]) => <article key={title} className="public-info-card [--card-start:270] rounded-2xl border border-slate-200 p-5"><span className={`grid h-10 w-10 place-items-center rounded-xl ${tone}`}><Icon name={icon} size={19} /></span><h3 className="mt-4 text-sm font-semibold">{title}</h3><p className="mt-2 text-xs leading-5 text-slate-600">{body}</p></article>)}</div></div></section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
