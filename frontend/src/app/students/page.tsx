import Link from "next/link";
import Icon from "@/components/Icon";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";
import LiveChatWidget from "@/components/LiveChatWidget";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";

const STEPS = [
  ["school", "Find your school", "Type your school name on the student form and pick it from the list."],
  ["userPlus", "Register as a student", "Fill in your details. School not listed? Just type its name and continue."],
  ["shield", "School approves you", "Your school checks your details and approves your account."],
  ["key", "Sign in", "Log in to the student portal with your email and password."],
] as const;

const FEATURE_ART: Record<string, string> = {
  "My attendance": "38-portal-icon-attendance", "My timetable": "39-portal-icon-timetable", Homework: "40-portal-icon-homework",
  "Notice board": "41-portal-icon-notices", "My fees": "42-portal-icon-fees",
};

const FEATURES = [
  ["idcard", "My ID card", "Download your school ID card."],
  ["calendarCheck", "My attendance", "See your day-by-day attendance record."],
  ["clock", "My timetable", "Check your class timetable for the week."],
  ["book", "Homework", "See homework set by your teachers."],
  ["layers", "Library", "Track books issued to you and their return dates."],
  ["megaphone", "Notice board", "Read school notices as soon as they are posted."],
  ["wallet", "My fees", "See your fee details and payments."],
  ["calendar", "Leave applications", "Apply for leave and follow its status."],
  ["exam", "Exams & schedule", "See upcoming exams and the exam schedule."],
  ["ticket", "Admit cards", "Download your exam admit cards."],
  ["chart", "Results & report card", "View your marks and download your report card."],
  ["star", "Rate teachers", "Give feedback on the teachers who teach you."],
] as const;

export default function StudentsPage() {
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="bg-[#f8f9fc] px-4 py-12 sm:px-8 sm:py-16">
      <div className="mx-auto max-w-7xl">
        <div className="light-hero relative isolate overflow-hidden rounded-[28px] bg-[#0e172a] px-6 py-10 text-white sm:px-10 sm:py-14">
          <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-emerald-400/20 blur-3xl" />
          <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-indigo-400/20 blur-3xl" />
          <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-emerald-200">For students</p>
          <h1 className="relative mt-3 max-w-2xl text-3xl font-semibold tracking-tight sm:text-5xl">Your school, in one student portal.</h1>
          <p className="relative mt-4 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Attendance, timetable, homework, notices, fees, exams and results — everything your school shares with you, in one place.</p>
          <div className="relative mt-7 flex flex-wrap gap-3">
            <Link href="/register/student" className="btn-primary !py-3 px-6"><Icon name="userPlus" size={16} className="mr-2" />New registration</Link>
            <Link href="/login/student" className="inline-flex items-center rounded-xl border border-white/20 bg-white/10 px-6 py-3 text-sm font-semibold text-white hover:bg-white/15"><Icon name="key" size={16} className="mr-2" />Student login</Link>
          </div>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/oshitech/37-student-portal-hero-dark.svg" alt="" aria-hidden="true" width={640} height={440} className="pointer-events-none absolute -bottom-4 right-6 hidden h-[88%] w-auto lg:block" />
        </div>
      </div>
    </section>

    <section className="px-4 py-12 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">How to join</p>
        <h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900">Four steps to your student account.</h2>
        <ol className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map(([icon, title, text], index) => (
            <li key={title} className="rounded-2xl border border-slate-200/80 p-5 shadow-sm">
              <div className="flex items-center gap-3">
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><Icon name={icon} size={18} /></span>
                <span className="text-xs font-bold text-slate-400">Step {index + 1}</span>
              </div>
              <h3 className="mt-4 text-sm font-semibold text-slate-900">{title}</h3>
              <p className="mt-1.5 text-xs leading-5 text-slate-500">{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>

    <section className="bg-[#f8f9fc] px-4 py-12 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">In the student portal</p>
        <h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900">What you can do after signing in.</h2>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(([icon, title, text]) => (
            <div key={title} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
              {FEATURE_ART[title] ? <img src={`/oshitech/${FEATURE_ART[title]}.svg`} alt="" aria-hidden="true" width={40} height={40} className="h-10 w-10" /> : <span className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-50 text-indigo-700"><Icon name={icon} size={18} /></span>}
              <h3 className="mt-4 text-sm font-semibold text-slate-900">{title}</h3>
              <p className="mt-1.5 text-xs leading-5 text-slate-500">{text}</p>
            </div>
          ))}
        </div>
      </div>
    </section>

    <section className="px-4 py-12 sm:px-8 sm:py-14">
      <div className="mx-auto grid max-w-7xl gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-violet-100 bg-gradient-to-br from-violet-50 to-white p-6 sm:p-8">
          <span className="grid h-11 w-11 place-items-center rounded-xl bg-violet-100 text-violet-700"><Icon name="award" size={20} /></span>
          <h2 className="mt-4 text-xl font-semibold text-slate-900">STRE — Student Talent Recognition Exam</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">An exam open to students beyond their own school. Register online, download your admit card and check your result on this website.</p>
          <Link href="/stre" className="mt-5 inline-flex items-center text-sm font-semibold text-violet-700 hover:text-violet-800">STRE registration and details<Icon name="arrow" size={15} className="ml-1.5" /></Link>
        </div>
        <div className="rounded-2xl border border-emerald-100 bg-gradient-to-br from-emerald-50 to-white p-6 sm:p-8">
          <span className="grid h-11 w-11 place-items-center rounded-xl bg-emerald-100 text-emerald-700"><Icon name="lock" size={20} /></span>
          <h2 className="mt-4 text-xl font-semibold text-slate-900">Your details stay private</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">Students are never listed publicly on this website. Only your own school can see your details, attendance, fees and marks.</p>
        </div>
      </div>
    </section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
