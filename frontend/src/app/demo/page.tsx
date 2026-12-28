import Link from "next/link";
import BookDemoForm from "@/components/BookDemoForm";
import Icon from "@/components/Icon";
import InteractiveProductDemo from "@/components/InteractiveProductDemo";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";

const HIGHLIGHTS = [
  ["layers", "Academics", "Years, courses, subjects and classrooms"],
  ["users", "People", "Teachers and students with their own portals"],
  ["exam", "Exams", "Schedules, admit cards with QR"],
  ["chart", "Results", "Marks, report cards, grade and rank"],
] as const;

const WALKTHROUGH = [
  ["calendar", "Pick a time that suits you", "Share a preferred date and time; we confirm by phone or email."],
  ["school", "See it with your school in mind", "We walk through the modules your school needs, step by step."],
  ["check", "Get your questions answered", "Setup, pricing plans, data and portals — ask anything."],
] as const;

export default function DemoPage() {
  return <main className="home-page min-h-screen overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="relative isolate overflow-hidden bg-[#f4f7ff] px-4 py-10 sm:px-8 sm:py-14">
      <div aria-hidden="true" className="absolute -left-28 -top-24 -z-10 h-80 w-80 rounded-full bg-indigo-300/30 blur-[100px]" />
      <div aria-hidden="true" className="absolute -right-24 bottom-0 -z-10 h-96 w-96 rounded-full bg-cyan-200/40 blur-[110px]" />
      <div className="mx-auto grid max-w-7xl items-center gap-10 lg:grid-cols-[.8fr_1.2fr] lg:gap-12">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/80 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[.16em] text-indigo-700 shadow-sm"><span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />Interactive product demo</span>
          <h1 className="mt-5 text-3xl font-semibold leading-[1.15] tracking-[-.03em] text-slate-950 sm:text-[2.6rem]">Explore the school workspace, <span className="bg-gradient-to-r from-indigo-700 via-sky-700 to-cyan-700 bg-clip-text text-transparent">one step at a time.</span></h1>
          <p className="mt-4 max-w-lg text-sm leading-6 text-slate-600 sm:text-base sm:leading-7">Click a section in the sample dashboard to see how academics, students, exams and results fit together. No login needed.</p>
          <ul className="mt-6 grid gap-2.5 sm:grid-cols-2">
            {HIGHLIGHTS.map(([icon, title, text]) => <li key={title} className="flex items-start gap-3 rounded-xl border border-white bg-white/70 p-3 shadow-sm backdrop-blur"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-indigo-50 text-indigo-600"><Icon name={icon} size={17} /></span><span><b className="block text-sm font-semibold text-slate-900">{title}</b><span className="text-xs leading-5 text-slate-500">{text}</span></span></li>)}
          </ul>
          <div className="mt-7 flex flex-wrap gap-3">
            <a href="#book-demo" className="btn-primary !py-3 px-5">Book a live walkthrough<Icon name="arrow" size={16} className="ml-2" /></a>
            <Link href="/modules" className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-3 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-indigo-200 hover:text-indigo-700">See all modules</Link>
          </div>
        </div>
        <div>
          <div className="demo-compact"><InteractiveProductDemo /></div>
          <p className="mt-4 flex items-center justify-center gap-1.5 text-center text-[11px] leading-5 text-slate-500"><Icon name="shield" size={13} />Sample information only — no school records are shown.</p>
        </div>
      </div>
    </section>

    <section className="px-4 py-12 sm:px-8 sm:py-16">
      <div id="book-demo" className="scroll-mt-24 mx-auto grid max-w-6xl gap-8 lg:grid-cols-[.85fr_1.15fr] lg:items-start">
        <div className="lg:sticky lg:top-28">
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Arrange a walkthrough</p>
          <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Book a free school demo</h2>
          <p className="mt-3 text-sm leading-6 text-slate-600">Share your school details and a preferred time. Our team will contact you to arrange a walkthrough.</p>
          <ol className="mt-6 space-y-4">
            {WALKTHROUGH.map(([icon, title, text], i) => <li key={title} className="flex gap-3.5"><span className="relative grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-indigo-600 text-white shadow-md shadow-indigo-200"><Icon name={icon} size={17} /><span className="absolute -right-1.5 -top-1.5 grid h-5 w-5 place-items-center rounded-full bg-white text-[10px] font-bold text-indigo-700 ring-1 ring-indigo-100">{i + 1}</span></span><span><b className="block text-sm font-semibold text-slate-900">{title}</b><span className="text-sm leading-6 text-slate-600">{text}</span></span></li>)}
          </ol>
          <div className="mt-6 flex items-center gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600"><img src="/logo-oshitech-96.png" alt="" aria-hidden="true" className="h-10 w-10 shrink-0 rounded-full bg-white object-contain" /><span>Prefer to talk first? <Link href="/contact" className="font-semibold text-indigo-700 hover:text-indigo-900">Contact us</Link> — Atal Incubation Centre, BHU, Varanasi.</span></div>
        </div>
        <div className="rounded-[26px] border border-indigo-100 bg-gradient-to-br from-indigo-50 via-white to-cyan-50 p-3 shadow-xl shadow-indigo-100/50 sm:p-4">
          <div className="public-info-card [--card-start:172] rounded-2xl border border-slate-200 bg-white p-5 sm:p-6"><BookDemoForm /></div>
        </div>
      </div>
    </section>
    <MarketingFooter />
  </main>;
}
