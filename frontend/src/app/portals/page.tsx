"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";

const portals = [
  { icon: "settings", title: "School administrator", text: "Set up academic records, manage staff and students, plan exams and review school activity.", tone: "bg-indigo-50 text-indigo-700" },
  { icon: "teacher", title: "Teacher", text: "See assigned classes and students, check exam details and enter marks for assigned subjects.", tone: "bg-sky-50 text-sky-700" },
  { icon: "ticket", title: "Exam controller", text: "Coordinate exams, subject schedules, admit cards and the result publishing process.", tone: "bg-amber-50 text-amber-700" },
  { icon: "student", title: "Student", text: "Find your profile, exam timetable, personal admit cards and published results.", tone: "bg-emerald-50 text-emerald-700" },
  { icon: "users", title: "Parent", text: "View linked children's attendance, school notices and published results.", tone: "bg-rose-50 text-rose-700" },
  { icon: "school", title: "Platform administrator", text: "Manage school workspaces and review platform level audit activity.", tone: "bg-violet-50 text-violet-700" },
];

export default function PortalsPage() {
  const { user } = useAuth();
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">One ERP · focused portals</p><h1 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">Everyone sees what they need. Nothing extra.</h1><p className="mt-4 max-w-md text-sm leading-6 text-slate-500">Role based access helps keep school records in the right hands, while common workflows stay connected.</p></div><img src="/oshitech/24-portals-roles.svg" alt="" aria-hidden="true" width={800} height={600} className="hidden h-44 w-auto shrink-0 sm:block" /></div><div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{portals.map((p) => <article key={p.title} className="public-info-card [--card-start:38] flex gap-4 rounded-2xl border border-slate-200/80 p-5 sm:p-6"><span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${p.tone}`}><Icon name={p.icon} /></span><div><h3 className="text-sm font-semibold text-slate-900">{p.title}</h3><p className="mt-2 text-xs leading-5 text-slate-500 sm:text-sm">{p.text}</p></div></article>)}</div></div></section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
