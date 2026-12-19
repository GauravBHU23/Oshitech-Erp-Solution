"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";

const modules = [
  { n: "01", icon: "book", title: "Academic foundation", text: "Set academic years, courses, subjects and classrooms in one connected structure.", tone: "bg-indigo-50 text-indigo-700" },
  { n: "02", icon: "users", title: "People & profiles", text: "Keep teacher and student records organized, with role based access to the right information.", tone: "bg-emerald-50 text-emerald-700" },
  { n: "03", icon: "classroom", title: "Teaching assignments", text: "Connect teachers with their classes and subjects so their workspace stays focused.", tone: "bg-sky-50 text-sky-700" },
  { n: "04", icon: "calendar", title: "Examination planning", text: "Create exams and subject schedules with dates, timings, venues and marks.", tone: "bg-amber-50 text-amber-700" },
  { n: "05", icon: "ticket", title: "Admit cards & QR", text: "Generate student admit cards with exam details and a QR code for verification.", tone: "bg-rose-50 text-rose-700" },
  { n: "06", icon: "chart", title: "Results & report cards", text: "Enter a whole class's marks at once, publish with a lock, and print report cards with grade and rank.", tone: "bg-violet-50 text-violet-700" },
  { n: "07", icon: "calendarCheck", title: "Daily attendance", text: "Teachers mark class attendance in one tap; students and admins see monthly percentages.", tone: "bg-cyan-50 text-cyan-700" },
  { n: "08", icon: "idcard", title: "ID cards with QR", text: "An identity card is issued automatically when a student joins, ready to print and verify by QR.", tone: "bg-orange-50 text-orange-700" },
];

export default function ModulesPage() {
  const { user } = useAuth();
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">The platform</p><h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">The everyday work of a school, connected.</h1><p className="mt-4 text-sm leading-6 text-slate-500 sm:text-base">A clear structure for academic records and exams, with each person working from their own portal.</p></div><div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{modules.map((m) => <article key={m.n} className="public-info-card [--card-start:232] group rounded-2xl border border-slate-200/80 p-5 transition hover:-translate-y-1 hover:border-indigo-200 hover:shadow-xl hover:shadow-indigo-100/50 sm:p-6"><div className="flex items-center justify-between"><span className={`grid h-11 w-11 place-items-center rounded-xl ${m.tone}`}><Icon name={m.icon} /></span><span className="text-xs font-semibold tracking-widest text-slate-500">{m.n}</span></div><h3 className="mt-5 text-base font-semibold text-slate-900">{m.title}</h3><p className="mt-2 text-sm leading-6 text-slate-500">{m.text}</p></article>)}</div></div></section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-[#20274a] px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
