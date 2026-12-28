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

    <section className="px-4 pt-8 sm:px-8 sm:pt-10">
      <div className="light-hero relative isolate mx-auto grid max-w-7xl items-center gap-8 overflow-hidden rounded-[28px] border border-indigo-100 bg-[#111b31] px-6 py-8 text-white sm:px-10 sm:py-10 lg:grid-cols-[1.15fr_.85fr]">
        <div aria-hidden="true" className="absolute -left-24 -top-24 -z-10 h-72 w-72 rounded-full bg-indigo-400/30 blur-3xl" />
        <div>
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-200">The platform · 8 modules</p>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">The everyday work of a school, connected.</h1>
          <p className="mt-4 max-w-xl text-sm leading-6 text-slate-300 sm:text-base sm:leading-7">A clear structure for academic records and exams, with each person working from their own portal.</p>
          <div className="mt-6 flex flex-wrap gap-3"><Link href="/demo" className="btn-primary !py-2.5 px-5">Try the demo<Icon name="arrow" size={16} className="ml-2" /></Link><Link href={user ? "/dashboard" : "/login"} className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-white/20">{user ? "Open dashboard" : "Portal login"}</Link></div>
        </div>
        <div className="mx-auto w-full max-w-[340px] overflow-hidden rounded-3xl bg-white/85 p-3 shadow-lg shadow-indigo-200/50 ring-1 ring-indigo-100"><img src="/oshitech/23-modules-grid.svg" alt="" aria-hidden="true" width={800} height={600} className="h-auto w-full rounded-2xl" /></div>
      </div>
    </section>

    <section className="px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">What is included</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Everything a school runs on.</h2></div><p className="max-w-md text-sm leading-6 text-slate-500">Each module works with the others, so data entered once shows up everywhere it is needed.</p></div>
        <div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{modules.map((m) => <article key={m.n} className="group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm transition duration-300 hover:-translate-y-1 hover:border-indigo-200 hover:shadow-xl hover:shadow-indigo-100/60">
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1 origin-left scale-x-0 bg-gradient-to-r from-indigo-500 to-sky-400 transition duration-300 group-hover:scale-x-100" />
          <div className="flex items-center justify-between"><span className="grid h-11 w-11 place-items-center rounded-xl bg-indigo-50 text-indigo-600 ring-1 ring-indigo-100 transition group-hover:bg-indigo-600 group-hover:text-white"><Icon name={m.icon} size={19} /></span><span className="rounded-full bg-slate-50 px-2 py-0.5 text-[11px] font-semibold tracking-wider text-slate-400 ring-1 ring-slate-200">{m.n}</span></div>
          <h3 className="mt-4 text-base font-semibold text-slate-900">{m.title}</h3>
          <p className="mt-1.5 text-sm leading-6 text-slate-500">{m.text}</p>
        </article>)}</div>
      </div>
    </section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
