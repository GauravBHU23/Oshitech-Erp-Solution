"use client";

import Image from "next/image";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";
import { oshitechAreas, oshitechMission, oshitechSkills, oshitechVision } from "@/lib/oshitechAreas";

const capabilities = [
  { id: "academic-structure", icon: "book", title: "Academic structure", text: "Organize academic years, courses, classes, subjects and classrooms so school records follow one consistent structure.", tone: "bg-indigo-50 text-indigo-700" },
  { id: "people-and-admissions", icon: "users", title: "People and admissions", text: "Manage student and teacher applications, profiles, school approval and the records connected to each person.", tone: "bg-emerald-50 text-emerald-700" },
  { icon: "classroom", title: "Teaching and attendance", text: "Assign teachers to classes and subjects, then record daily attendance from the teacher workspace.", tone: "bg-sky-50 text-sky-700" },
  { id: "exams-and-scheduling", icon: "calendar", title: "Exams and scheduling", text: "Plan exams with subjects, dates, time slots, venues and marks in a shared school calendar.", tone: "bg-amber-50 text-amber-700" },
  { icon: "ticket", title: "Admit cards and identity", text: "Prepare printable admit cards and student ID cards with QR codes for quick verification.", tone: "bg-rose-50 text-rose-700" },
  { icon: "chart", title: "Marks and report cards", text: "Enter marks, review class results, publish them when ready and prepare report cards with grades and ranks.", tone: "bg-violet-50 text-violet-700" },
];

const MODULE_ART = ["27-erp-module-academic-structure", "28-erp-module-people-admissions", "29-erp-module-teaching-attendance", "30-erp-module-exams-scheduling", "31-erp-module-admit-cards-id", "32-erp-module-marks-report-cards"];
const STEP_ART = ["33-erp-step1-set-up-school", "34-erp-step2-invite-people", "35-erp-step3-run-school-day", "36-erp-step4-review-share"];

const roles = [
  { name: "School administrators", text: "Set up school academics, manage people and oversee day-to-day records.", icon: "school", tone: "bg-indigo-50 text-indigo-700" },
  { name: "Teachers", text: "Open assigned classes, work with student lists and record attendance or marks.", icon: "teacher", tone: "bg-emerald-50 text-emerald-700" },
  { name: "Students and parents", text: "Use linked portals to see relevant school information and learning records.", icon: "users", tone: "bg-sky-50 text-sky-700" },
  { name: "Exam teams", text: "Coordinate exam schedules, candidate records, attendance and published results.", icon: "exam", tone: "bg-amber-50 text-amber-700" },
];

const steps = [
  ["01", "Set up your school", "Add academic years, classes, subjects and the school structure."],
  ["02", "Invite and organize people", "Create or approve teacher and student records, then assign responsibilities."],
  ["03", "Run the school day", "Use role based portals for teaching, attendance, examinations and student services."],
  ["04", "Review and share outcomes", "Enter marks, review reports and publish results when they are ready."],
];

export default function EducationErpPage() {
  const { user } = useAuth();
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="light-hero relative isolate overflow-hidden bg-[#111b31] text-white">
      <div className="absolute -right-32 -top-44 -z-10 h-[520px] w-[520px] rounded-full bg-indigo-500/25 blur-[110px]" />
      <div className="absolute -bottom-56 left-[18%] -z-10 h-[400px] w-[400px] rounded-full bg-cyan-400/10 blur-[100px]" />
      <div className="mx-auto grid max-w-7xl items-center gap-8 px-4 py-12 sm:px-8 sm:py-16 lg:grid-cols-[1fr_1.05fr] lg:py-20">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[.07] px-3.5 py-1.5 text-[11px] font-semibold text-indigo-100"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />OSHITECH · LEARN. INNOVATE. GROW.</div>
          <h1 className="mt-5 text-4xl font-semibold leading-[1.08] tracking-[-.035em] sm:text-5xl">Education, technology and talent, in one place.</h1>
          <p className="mt-5 max-w-xl text-sm leading-7 text-slate-300 sm:text-base">From a complete school ERP to digital learning, skill development and the STRE talent exam, OSHITECH helps students, teachers and institutions learn and grow.</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link href={user ? "/dashboard" : "/login"} className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-400">{user ? "Open your workspace" : "Explore portal login"}<Icon name="arrow" size={16} /></Link>
            <Link href="/modules" className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/[.06] px-5 py-3 text-sm font-semibold text-white transition hover:bg-white/[.12]">View all modules<Icon name="arrow" size={16} /></Link>
          </div>
          <div className="mt-7 flex flex-wrap gap-x-5 gap-y-2 text-xs text-slate-300">
            <span className="inline-flex items-center gap-2"><Icon name="check" size={15} />School ERP &amp; portals</span>
            <span className="inline-flex items-center gap-2"><Icon name="check" size={15} />STRE talent exam</span>
            <span className="inline-flex items-center gap-2"><Icon name="check" size={15} />Skills &amp; digital learning</span>
          </div>
        </div>
        <div className="relative mx-auto w-full max-w-2xl">
          <Image src="/oshitech/01-hero-dashboard.svg" alt="Illustration of the Oshitech school management dashboard" width={1600} height={900} priority className="w-full rounded-2xl border border-white/10 bg-white/[.04] shadow-2xl shadow-black/30" />
          <div className="absolute -bottom-4 left-3 right-3 grid grid-cols-3 gap-2 sm:left-6 sm:right-6 sm:gap-3">
            {[["Academics", "bg-indigo-500", "#academic-structure"], ["People", "bg-emerald-500", "#people-and-admissions"], ["Exams", "bg-amber-500", "#exams-and-scheduling"]].map(([label, color, href]) => <Link key={label} href={href} className="flex items-center justify-center gap-2 rounded-xl border border-white/10 bg-[#1c2942]/95 px-2 py-2.5 shadow-lg backdrop-blur transition hover:-translate-y-0.5 hover:bg-indigo-600 sm:px-4"><span className={`h-2 w-2 rounded-full ${color}`} /><span className="text-[11px] font-semibold text-white sm:text-xs">{label}</span></Link>)}
          </div>
        </div>
      </div>
    </section>

    <section id="what-we-provide" className="scroll-mt-24 px-4 pt-14 sm:px-8 sm:pt-18">
      <div className="mx-auto max-w-7xl">
        <div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">What we provide</p><h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">What OSHITECH provides.</h2><p className="mt-4 text-sm leading-7 text-slate-600 sm:text-base">OSHITECH brings digital learning, skill development, school management and technology solutions together for students, teachers and institutions.</p></div>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {oshitechAreas.map(([image, title, description]) => <article key={title} className="flex gap-4 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm transition hover:-translate-y-1 hover:shadow-lg sm:p-6"><Image src={`/oshitech/${image}.svg`} width={44} height={44} alt="" className="h-11 w-11 shrink-0" /><div><h3 className="text-base font-semibold text-slate-900">{title}</h3><p className="mt-1.5 text-sm leading-6 text-slate-600">{description}</p></div></article>)}
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <article className="rounded-2xl border border-indigo-100 bg-indigo-50/60 p-5 sm:p-6"><div className="flex items-center gap-3"><img src="/logo-oshitech-96.png" alt="" aria-hidden="true" width={40} height={40} className="h-10 w-10 shrink-0 rounded-xl bg-white p-1 shadow-sm" /><h3 className="text-sm font-semibold text-indigo-900">Our mission</h3></div><p className="mt-1.5 text-sm leading-6 text-slate-600">{oshitechMission}</p></article>
          <article className="rounded-2xl border border-emerald-100 bg-emerald-50/60 p-5 sm:p-6"><div className="flex items-center gap-3"><img src="/logo-oshitech-96.png" alt="" aria-hidden="true" width={40} height={40} className="h-10 w-10 shrink-0 rounded-xl bg-white p-1 shadow-sm" /><h3 className="text-sm font-semibold text-emerald-900">Our vision</h3></div><p className="mt-1.5 text-sm leading-6 text-slate-600">{oshitechVision}</p></article>
        </div>
        <div className="mt-4 flex flex-col gap-5 rounded-2xl border border-indigo-100 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:p-6">
          <Image src="/oshitech/06-icon-stre-trophy.svg" width={52} height={52} alt="" className="h-13 w-13 shrink-0" />
          <div className="flex-1"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">We also conduct</p><h3 className="mt-1 text-lg font-semibold text-slate-900">STRE – Student Talent Recognition Exam</h3><p className="mt-1.5 text-sm leading-6 text-slate-600">A talent exam for school students with online registration, admit cards, an online exam and published merit results.</p></div>
          <Link href="/stre/about" className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-700">About STRE<Icon name="arrow" size={16} /></Link>
        </div>
      </div>
    </section>

    <section id="skill-programmes" className="scroll-mt-24 px-4 pt-14 sm:px-8 sm:pt-18">
      <div className="mx-auto max-w-7xl">
        <div className="flex flex-col justify-between gap-5 md:flex-row md:items-end">
          <div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Oshitech Learning Portal</p><h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Skill programmes for every level.</h2><p className="mt-4 text-sm leading-7 text-slate-600 sm:text-base">Online and offline training in technology, data, digital and professional skills. STRE participants get free learning at their own level.</p></div>
          <Link href="/stre/about#learning" className="inline-flex shrink-0 items-center gap-2 self-start rounded-xl border border-indigo-200 bg-white px-5 py-3 text-sm font-semibold text-indigo-700 shadow-sm transition hover:border-indigo-300 hover:bg-indigo-50 md:self-auto">Free learning with STRE<Icon name="arrow" size={16} /></Link>
        </div>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[["Section A · Classes 3–5", "Scratch games, robotics basics, creative and logical thinking.", "student"], ["Section B · Classes 6–12", "Python, Java, website and app development, game development, digital marketing, hackathons.", "classroom"], ["Sections C & D · Graduation and postgraduation", "Choose any four skills free from the categories below.", "award"]].map(([title, text, icon]) => <article key={title} className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-indigo-50/80 to-white p-5 shadow-sm sm:p-6"><span className="grid h-10 w-10 place-items-center rounded-xl bg-white text-indigo-600 shadow-sm ring-1 ring-indigo-100"><Icon name={icon} size={18} /></span><h3 className="mt-3 text-base font-semibold text-slate-900">{title}</h3><p className="mt-1.5 text-sm leading-6 text-slate-600">{text}</p></article>)}
          {oshitechSkills.map(([title, items]) => <article key={title} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm transition hover:-translate-y-1 hover:shadow-lg sm:p-6"><span className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Icon name="book" size={18} /></span><h3 className="mt-3 text-base font-semibold text-slate-900">{title}</h3><div className="mt-3 flex flex-wrap gap-1.5">{items.replace(/\.$/, "").split(/, | and (?=[A-Z])/).map((item) => <span key={item} className="rounded-full bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 ring-1 ring-slate-200">{item}</span>)}</div></article>)}
        </div>
      </div>
    </section>

    <section className="px-4 py-14 sm:px-8 sm:py-18">
      <div className="mx-auto max-w-7xl">
        <div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">One connected platform</p><h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">The important parts of school work, together.</h2><p className="mt-4 text-sm leading-7 text-slate-600 sm:text-base">Keep core records connected from academic setup through classroom work, examinations and student services.</p></div>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {capabilities.map((item, index) => <article id={item.id} key={item.title} className={`scroll-mt-24 public-info-card rounded-2xl border border-slate-200/80 p-5 shadow-sm transition hover:-translate-y-1 hover:shadow-lg sm:p-6 ${["[--card-hue:244]", "[--card-hue:158]", "[--card-hue:203]", "[--card-hue:39]", "[--card-hue:351]", "[--card-hue:269]"][index]}`}><Image src={`/oshitech/${MODULE_ART[index]}.svg`} width={48} height={48} alt="" className="h-12 w-12" /><h3 className="mt-5 text-base font-semibold text-slate-900">{item.title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{item.text}</p></article>)}
        </div>
      </div>
    </section>

    <section className="bg-[#f7f8fc] px-4 py-14 sm:px-8 sm:py-18">
      <div className="mx-auto grid max-w-7xl items-center gap-8 lg:grid-cols-[.9fr_1.1fr]">
        <div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Made for the school community</p><h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">The right workspace for every role.</h2><p className="mt-4 text-sm leading-7 text-slate-600">People see the records and tools connected to their responsibilities, while school teams keep the wider picture organized.</p><Link href="/portals" className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-indigo-700 hover:text-indigo-900">Explore the portals<Icon name="arrow" size={16} /></Link></div>
        <div className="grid gap-3 sm:grid-cols-2">{roles.map((role, index) => <article key={role.name} className={`public-info-card rounded-2xl border border-slate-200 bg-white p-5 ${["[--card-hue:244]", "[--card-hue:158]", "[--card-hue:203]", "[--card-hue:39]"][index]}`}><span className={`grid h-10 w-10 place-items-center rounded-xl ${role.tone}`}><Icon name={role.icon} /></span><h3 className="mt-4 text-sm font-semibold text-slate-900">{role.name}</h3><p className="mt-2 text-xs leading-5 text-slate-600">{role.text}</p></article>)}</div>
      </div>
    </section>

    <section className="px-4 py-14 sm:px-8 sm:py-18">
      <div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">How it comes together</p><h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">A practical flow from setup to results.</h2><p className="mt-4 text-sm leading-6 text-slate-600">Start with the school structure, then let connected records support everyday work.</p></div>
        <div className="mt-8 grid gap-3 md:grid-cols-4">{steps.map(([number, title, text], index) => <article key={number} className={`public-info-card rounded-2xl border border-slate-200 p-5 [--card-hue:220] ${index === 0 ? "[--card-hue:244]" : index === 1 ? "[--card-hue:158]" : index === 2 ? "[--card-hue:203]" : "[--card-hue:39]"}`}><div className="flex items-center justify-between"><Image src={`/oshitech/${STEP_ART[index]}.svg`} width={44} height={44} alt="" className="h-11 w-11" /><span className="text-xs font-bold tracking-[.16em] text-indigo-700">{number}</span></div><h3 className="mt-4 text-sm font-semibold text-slate-900">{title}</h3><p className="mt-2 text-xs leading-5 text-slate-600">{text}</p></article>)}</div>
      </div>
    </section>

    <section className="px-4 pb-14 sm:px-8 sm:pb-18"><div className="mx-auto flex max-w-7xl flex-col justify-between gap-6 overflow-hidden rounded-[26px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 p-6 sm:p-9 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Get to know Oshitech</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">See how the school workspace fits together.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Browse the academic modules or open a product demo to explore the platform in action.</p></div><div className="flex flex-wrap gap-3"><Link href="/demo" className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-indigo-700">See the demo<Icon name="arrow" size={16} /></Link><Link href="/modules" className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 transition hover:border-indigo-300 hover:text-indigo-700">Browse modules</Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
