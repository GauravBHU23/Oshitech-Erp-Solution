"use client";
import { useEffect, useRef } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import PublicTicker from "@/components/PublicTicker";
import PublicOverview from "@/components/PublicOverview";
import PublicNoticeBoardPreview from "@/components/PublicNoticeBoardPreview";
import TeacherDirectory from "@/components/TeacherDirectory";
import MentorShowcase from "@/components/MentorShowcase";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";
import { shortDate, usePublicNotices } from "@/lib/publicNotices";

const aboutPoints = [
  { title: "Connected school workflows", text: "Manage academic operations and school records through one shared platform.", tone: "bg-indigo-50" },
  { title: "Purpose-built portals", text: "Give administrators, teachers, students, and exam teams the views and tools relevant to their role.", tone: "bg-emerald-50" },
  { title: "Clear application journeys", text: "Students and teachers can apply online, with school review and approval built into the process.", tone: "bg-sky-50" },
];

const securityPoints = [
  { icon: "shield", title: "School scoped records", text: "School data is separated so each school works inside its own workspace.", tone: "bg-indigo-100 text-indigo-700" },
  { icon: "lock", title: "Protected sign in", text: "Secure session cookies and request protection help safeguard portal access.", tone: "bg-emerald-100 text-emerald-700" },
  { icon: "users", title: "Role based access", text: "Admin, teacher, student and exam controller have separate views and permissions.", tone: "bg-sky-100 text-sky-700" },
  { icon: "chart", title: "Change history", text: "Important record changes and exam result actions are recorded for review.", tone: "bg-amber-100 text-amber-700" },
];

const workflowSteps = [
  { n: "01", title: "Set up academics", text: "Create the year, courses, subjects and classrooms." },
  { n: "02", title: "Add your people", text: "Create teacher and student profiles, then assign teaching responsibilities." },
  { n: "03", title: "Plan examinations", text: "Create exams, add subject schedules and generate admit cards." },
  { n: "04", title: "Enter & publish results", text: "Record marks, review results and publish them when ready." },
];

const exploreLinks = [
  { title: "About us", href: "/about", icon: "book", tone: "bg-indigo-50 text-indigo-700" },
  { title: "Platform modules", href: "/modules", icon: "layers", tone: "bg-sky-50 text-sky-700" },
  { title: "Portals", href: "/portals", icon: "users", tone: "bg-emerald-50 text-emerald-700" },
  { title: "Teachers", href: "/teachers", icon: "teacher", tone: "bg-amber-50 text-amber-700" },
  { title: "Notices", href: "/notices", icon: "bell", tone: "bg-rose-50 text-rose-700" },
  { title: "How it works", href: "/how-it-works", icon: "calendar", tone: "bg-violet-50 text-violet-700" },
  { title: "Security", href: "/security", icon: "shield", tone: "bg-cyan-50 text-cyan-700" },
  { title: "Contact us", href: "/contact", icon: "megaphone", tone: "bg-orange-50 text-orange-700" },
  { title: "Support", href: "/support", icon: "ticket", tone: "bg-fuchsia-50 text-fuchsia-700" },
];

const topModules = [
  { n: "01", icon: "book", title: "Academic foundation", text: "Set academic years, courses, subjects and classrooms in one connected structure." },
  { n: "02", icon: "users", title: "People & profiles", text: "Keep teacher and student records organized, with role based access to the right information." },
  { n: "03", icon: "classroom", title: "Teaching assignments", text: "Connect teachers with their classes and subjects so their workspace stays focused." },
  { n: "04", icon: "calendar", title: "Examination planning", text: "Create exams and subject schedules with dates, timings, venues and marks." },
  { n: "05", icon: "ticket", title: "Admit cards & QR", text: "Generate student admit cards with exam details and a QR code for verification." },
  { n: "06", icon: "chart", title: "Results & report cards", text: "Enter a whole class's marks at once, publish with a lock, and print report cards with grade and rank." },
  { n: "07", icon: "calendarCheck", title: "Daily attendance", text: "Teachers mark class attendance in one tap; students and admins see monthly percentages." },
  { n: "08", icon: "idcard", title: "ID cards with QR", text: "An identity card is issued automatically on admission, ready to print and verify by QR." },
];

const topPortals = [
  { icon: "settings", title: "School administrator", text: "Set up academic records, manage staff and students, plan exams and review school activity.", tone: "bg-indigo-50 text-indigo-700" },
  { icon: "teacher", title: "Teacher", text: "See assigned classes and students, check exam details and enter marks for assigned subjects.", tone: "bg-sky-50 text-sky-700" },
  { icon: "student", title: "Student", text: "Find your profile, exam timetable, personal admit cards and published results.", tone: "bg-emerald-50 text-emerald-700" },
  { icon: "users", title: "Parent", text: "View linked children's attendance, school notices and published results.", tone: "bg-rose-50 text-rose-700" },
];

function HeroVideo() {
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
    const mobileViewport = window.matchMedia("(max-width: 767px)");
    const syncPlayback = () => {
      if (motionPreference.matches) {
        video.pause();
        video.currentTime = 0;
      } else {
        void video.play().catch(() => {});
      }
    };
    const syncSource = () => {
      const isMobile = mobileViewport.matches;
      const poster = isMobile
        ? "/video/oshitech-mobile-1080x1100-poster.jpg"
        : "/video/oshitech-desktop-1920x640-poster.jpg";
      const format = isMobile || !video.canPlayType("video/webm") ? "mp4" : "webm";
      const source = isMobile
        ? `/video/oshitech-mobile-1080x1100.${format}`
        : `/video/oshitech-desktop-1920x640.${format}`;
      video.poster = poster;
      video.src = source;
      video.load();
      syncPlayback();
    };

    syncSource();
    motionPreference.addEventListener("change", syncPlayback);
    mobileViewport.addEventListener("change", syncSource);
    return () => {
      motionPreference.removeEventListener("change", syncPlayback);
      mobileViewport.removeEventListener("change", syncSource);
    };
  }, []);

  return (
    <div aria-hidden="true" className="hero-slideshow absolute inset-0 -z-10">
      <video
        ref={videoRef}
        className="hero-slideshow__video"
        muted
        loop
        playsInline
        preload="metadata"
        poster="/video/oshitech-desktop-1920x640-poster.jpg"
      />
    </div>
  );
}

export default function Home() {
  const { user } = useAuth();
  const noticeData = usePublicNotices();
  return <main className="home-page overflow-hidden bg-white text-slate-900">
    <SiteHeader />
    <PublicTicker />

    <section id="overview" className="scroll-mt-32 relative isolate overflow-hidden bg-[#f8fafc] text-slate-900">
      <HeroVideo />
      <div className="absolute inset-0 -z-10 opacity-30" style={{ backgroundImage: "radial-gradient(#8795b8 0.7px, transparent 0.7px)", backgroundSize: "20px 20px" }} />
      <div className="home-hero__glow home-hero__glow--indigo absolute -left-40 top-[-180px] -z-10 h-[480px] w-[480px] rounded-full bg-indigo-300/25 blur-[100px]" />
      <div className="home-hero__glow home-hero__glow--cyan absolute right-[-140px] bottom-[-260px] -z-10 h-[550px] w-[550px] rounded-full bg-cyan-300/20 blur-[110px]" />
      <div className="mx-auto grid max-w-7xl items-center gap-8 px-4 py-9 sm:px-8 sm:py-14 lg:grid-cols-1 lg:py-16">
        <div className="animate-rise-in mx-auto w-full max-w-4xl text-center">
          <div className="home-hero__eyebrow inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/80 px-3.5 py-1.5 text-[11px] font-medium text-indigo-800 backdrop-blur-sm"><span className="h-1.5 w-1.5 rounded-full bg-cyan-600" />A smarter school operations platform</div>
          <h1 className="mx-auto mt-4 max-w-4xl text-[32px] font-semibold leading-[1.1] tracking-[-.04em] text-slate-900 sm:mt-6 sm:text-5xl lg:text-[56px]">Every part of your school, <span className="home-hero__highlight bg-gradient-to-r from-indigo-700 via-sky-700 to-cyan-800 bg-clip-text text-transparent">working together.</span></h1>
          <p className="home-hero__description mx-auto mt-6 max-w-2xl text-sm leading-7 text-slate-700 sm:text-base">Bring academic setup, people, classes and examinations into one connected ERP. Give administrators, teachers and students a portal built around what they need to do.</p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link href={user ? "/dashboard" : "/login"} className="home-hero__primary inline-flex items-center gap-2 rounded-xl bg-[#20274a] px-5 py-3 text-sm font-semibold text-white shadow-lg transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Go to your workspace" : "Sign in to your portal"}<Icon name="arrow" size={17} /></Link>
            <a href="#explore" className="home-hero__secondary rounded-xl border border-slate-300 bg-white/45 px-5 py-3 text-sm font-medium text-slate-700 backdrop-blur-sm transition hover:bg-white/75">Explore the platform</a>
          </div>
          <div className="home-hero__proof mt-8 flex flex-wrap justify-center gap-x-5 gap-y-2 text-[11px] text-slate-700">
            <span className="inline-flex items-center gap-1.5"><Icon name="users" size={14} /> Separate role based portals</span>
            <span className="inline-flex items-center gap-1.5"><Icon name="school" size={14} /> School scoped records</span>
            <span className="inline-flex items-center gap-1.5"><Icon name="exam" size={14} /> Exam to result workflow</span>
          </div>
        </div>
      </div>
    </section>

    <PublicOverview />

    <section className="bg-[#f8f9fc] px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">The platform</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">The everyday work of a school, connected.</h2></div><Link href="/modules" className="inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:text-indigo-800">See all modules<Icon name="arrow" size={15} /></Link></div><div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{topModules.map((m) => <article key={m.n} className="group rounded-2xl border border-slate-200/80 bg-white p-5 transition hover:-translate-y-1 hover:border-indigo-200 hover:shadow-xl hover:shadow-indigo-100/50"><div className="flex items-center justify-between"><span className="grid h-11 w-11 place-items-center rounded-xl bg-indigo-50 text-indigo-700 transition group-hover:bg-indigo-600 group-hover:text-white"><Icon name={m.icon} /></span><span className="text-xs font-semibold tracking-widest text-slate-300">{m.n}</span></div><h3 className="mt-4 text-sm font-semibold text-slate-900">{m.title}</h3><p className="mt-2 text-xs leading-5 text-slate-500">{m.text}</p></article>)}</div></div></section>

    <section id="workflow" className="scroll-mt-32 px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">A connected workflow</p>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">From academic setup to published results.</h2>
          <p className="mt-4 text-sm leading-6 text-slate-500">The structure you create is used across classrooms, exams and student services.</p>
        </div>
        <div className="mt-7 grid gap-3 md:grid-cols-4">
          {workflowSteps.map((step, i) => <div key={step.n} className="relative rounded-2xl border border-slate-200 bg-white p-5"><div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-full bg-[#20274a] text-xs font-semibold text-white">{step.n}</span>{i < workflowSteps.length - 1 && <span className="hidden flex-1 border-t border-dashed border-slate-300 md:block" />}</div><h3 className="mt-5 text-sm font-semibold text-slate-900">{step.title}</h3><p className="mt-2 text-xs leading-5 text-slate-500">{step.text}</p></div>)}
        </div>
      </div>
    </section>

    <section className="bg-[#f8f9fc] px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">One ERP · focused portals</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Everyone sees what they need. Nothing extra.</h2></div><Link href="/portals" className="inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:text-indigo-800">See all portals<Icon name="arrow" size={15} /></Link></div><div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{topPortals.map((p) => <div key={p.title} className="flex h-full flex-col rounded-2xl border border-slate-200/80 bg-white p-5 transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"><span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${p.tone}`}><Icon name={p.icon} /></span><h3 className="mt-4 text-sm font-semibold text-slate-900">{p.title}</h3><p className="mt-2 text-xs leading-5 text-slate-500">{p.text}</p></div>)}</div></div></section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl">
      <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Get started</p>
      <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Everything a new visitor needs.</h2>
      <div className="mt-6 grid items-stretch gap-5 lg:grid-cols-3">
      <div className="stre-promo group flex h-full flex-col rounded-2xl border border-violet-200/80 bg-gradient-to-b from-violet-50 to-white p-6 shadow-sm shadow-violet-900/[0.03] transition hover:-translate-y-0.5 hover:border-violet-300 hover:shadow-lg hover:shadow-violet-900/[0.08]">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-violet-600 text-white shadow-sm shadow-violet-600/30 ring-4 ring-violet-100"><Icon name="award" size={20} /></span>
        <p className="mt-4 text-[10px] font-bold uppercase tracking-[.16em] text-violet-700">Upcoming exam</p>
        <p className="mt-1.5 text-base font-semibold text-slate-900">{noticeData?.stre?.title ?? "STRE — Student Talent Recognition Exam"}</p>
        <p className="mt-1.5 text-xs leading-5 text-slate-600">{noticeData?.stre ? `Exam on ${shortDate(noticeData.stre.exam_date)} (tentative) · Registration closes ${shortDate(noticeData.stre.last_date)}${Number(noticeData.stre.fee) > 0 ? ` · Fee ₹${Number(noticeData.stre.fee).toLocaleString("en-IN")}` : " · Free"}` : "Registration opens soon. Check status or download your admit card anytime."}</p>
        <div className="mt-4 flex flex-1 flex-col justify-end border-t border-violet-100 pt-4">
          <Link href="/stre" className="group/btn flex items-center justify-between rounded-xl bg-violet-600 px-3.5 py-2.5 text-xs font-semibold text-white shadow-sm shadow-violet-600/25 transition hover:bg-violet-700">{noticeData?.stre ? "Register now" : "Check status"}<Icon name="arrow" size={13} className="transition group-hover/btn:translate-x-0.5" /></Link>
        </div>
      </div>
      <div className="group flex h-full flex-col rounded-2xl border border-emerald-200/80 bg-gradient-to-b from-emerald-50 to-white p-6 shadow-sm shadow-emerald-900/[0.03] transition hover:-translate-y-0.5 hover:border-emerald-300 hover:shadow-lg hover:shadow-emerald-900/[0.08]">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-emerald-600 text-white shadow-sm shadow-emerald-600/30 ring-4 ring-emerald-100"><Icon name="userPlus" size={20} /></span>
        <p className="mt-4 text-base font-semibold text-slate-900">Apply to a school</p>
        <p className="mt-1.5 text-xs leading-5 text-slate-600">New here? Apply for admission or as a teacher with your school code — the school reviews and approves it.</p>
        <div className="mt-4 grid flex-1 grid-cols-2 items-end gap-2 border-t border-emerald-100 pt-4">
          <Link href="/register/student" className="group/btn flex items-center justify-between rounded-xl bg-emerald-600 px-3 py-2.5 text-xs font-semibold text-white shadow-sm shadow-emerald-600/25 transition hover:bg-emerald-700">Admission<Icon name="arrow" size={13} className="transition group-hover/btn:translate-x-0.5" /></Link>
          <Link href="/register/teacher" className="group/btn flex items-center justify-between rounded-xl bg-emerald-600 px-3 py-2.5 text-xs font-semibold text-white shadow-sm shadow-emerald-600/25 transition hover:bg-emerald-700">Teacher application<Icon name="arrow" size={13} className="transition group-hover/btn:translate-x-0.5" /></Link>
        </div>
      </div>
      <div className="group flex h-full flex-col rounded-2xl border border-indigo-200/80 bg-gradient-to-b from-indigo-50 to-white p-6 shadow-sm shadow-indigo-900/[0.03] transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-lg hover:shadow-indigo-900/[0.08]">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-indigo-600 text-white shadow-sm shadow-indigo-600/30 ring-4 ring-indigo-100"><Icon name="ticket" size={20} /></span>
        <p className="mt-4 text-base font-semibold text-slate-900">Check your STRE status</p>
        <p className="mt-1.5 text-xs leading-5 text-slate-600">Already registered? Check status, download your admit card or view your result — no login needed.</p>
        <div className="mt-4 grid flex-1 grid-cols-2 items-end gap-2 border-t border-indigo-100 pt-4">
          <Link href="/stre/status" className="group/btn flex items-center justify-between rounded-xl bg-indigo-600 px-3 py-2.5 text-xs font-semibold text-white shadow-sm shadow-indigo-600/25 transition hover:bg-indigo-700">Status<Icon name="arrow" size={13} className="transition group-hover/btn:translate-x-0.5" /></Link>
          <Link href="/stre/admit-card" className="group/btn flex items-center justify-between rounded-xl bg-indigo-600 px-3 py-2.5 text-xs font-semibold text-white shadow-sm shadow-indigo-600/25 transition hover:bg-indigo-700">Admit card<Icon name="arrow" size={13} className="transition group-hover/btn:translate-x-0.5" /></Link>
          <Link href="/stre/result" className="group/btn col-span-2 flex items-center justify-between rounded-xl bg-indigo-600 px-3 py-2.5 text-xs font-semibold text-white shadow-sm shadow-indigo-600/25 transition hover:bg-indigo-700">View result<Icon name="arrow" size={13} className="transition group-hover/btn:translate-x-0.5" /></Link>
        </div>
      </div>
    </div></div></section>

    <section id="security" className="scroll-mt-32 bg-[#f8f9fc] px-4 py-10 text-slate-900 sm:px-8 sm:py-14">
      <div className="mx-auto grid max-w-7xl gap-10 lg:grid-cols-[.8fr_1.2fr] lg:items-center">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Built for responsible access</p>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">School records stay in the right workspace.</h2>
          <p className="mt-4 max-w-lg text-sm leading-6 text-slate-600">Oshitech keeps portal access tied to each person&apos;s role and school. Student and teacher applications are reviewed by the school admin; profiles stay inactive until approved and placed.</p>
          <Link href={user ? "/dashboard" : "/login"} className="mt-6 inline-flex items-center gap-2 rounded-xl bg-[#20274a] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700">{user ? "Open your workspace" : "Choose your portal"}<Icon name="arrow" size={16} /></Link>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {securityPoints.map((point) => <article key={point.title} className="rounded-2xl border border-slate-200 bg-white p-5"><span className={`grid h-10 w-10 place-items-center rounded-xl ${point.tone}`}><Icon name={point.icon} size={19} /></span><h3 className="mt-4 text-sm font-semibold">{point.title}</h3><p className="mt-2 text-xs leading-5 text-slate-600">{point.text}</p></article>)}
        </div>
      </div>
    </section>

    <PublicNoticeBoardPreview />

    <TeacherDirectory />

    <MentorShowcase />

    <section id="about" className="scroll-mt-32 px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <div className="grid gap-8 lg:grid-cols-[.85fr_1.15fr] lg:items-start">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">About Oshitech</p>
            <h2 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Education workflows, connected in one place.</h2>
          </div>
          <p className="max-w-2xl text-sm leading-6 text-slate-600 lg:mt-9">Oshitech Education ERP brings school operations, learning workflows, and exam services together through clear, role-based portals for school administrators, teachers, students, and exam teams.</p>
        </div>
        <div className="mt-8 grid gap-4 sm:grid-cols-3">
          {aboutPoints.map((point) => <article key={point.title} className={`rounded-2xl border border-slate-200/60 ${point.tone} p-5 sm:p-6`}><h3 className="text-sm font-semibold text-slate-900">{point.title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{point.text}</p></article>)}
        </div>
      </div>
    </section>

    <section id="explore" className="scroll-mt-32 px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Explore Oshitech</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Everything about the platform, one tap away.</h2></div><div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{exploreLinks.map((item) => <Link key={item.href} href={item.href} className="group flex items-center gap-3 rounded-2xl border border-slate-200/80 bg-white p-5 transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"><span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${item.tone}`}><Icon name={item.icon} /></span><span className="min-w-0 flex-1 text-sm font-semibold text-slate-800">{item.title}</span><Icon name="arrow" size={16} className="text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-indigo-500" /></Link>)}</div></div></section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><div className="flex shrink-0 flex-wrap items-center gap-3"><Link href="/demo" className="inline-flex items-center justify-center gap-2 rounded-xl border border-indigo-200 bg-white px-5 py-3 text-sm font-semibold text-indigo-700 transition hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-indigo-50">Book a free demo</Link><Link href={user ? "/dashboard" : "/login"} className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#20274a] px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></div></section>

    <section id="faq" className="scroll-mt-32 bg-slate-50 px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-4xl">
        <div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Help and answers</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Frequently asked questions</h2><p className="mt-3 text-sm leading-6 text-slate-500">Quick answers about admission, sign-in and school access.</p></div>
        <div className="mt-7 space-y-3">
          {[
            ["How does a student admission or teacher application get approved?", "The school reviews each application. The account can sign in after the school approves it and assigns the required school details."],
            ["Will a student receive a roll number automatically?", "The school system generates the roll number when the student is admitted or placed, following that school's setup."],
            ["When can students see exam results?", "Students can see results after the school publishes them. Draft or unpublished marks stay private."],
            ["How does a parent get portal access?", "The school admin creates or links the parent account to the child. Parents sign in from the same portal login page and only see children explicitly linked to their account."],
            ["What should I do if I cannot sign in?", "Use the forgot-password option or contact the school office. School staff can check the account approval and portal role."],
          ].map(([question, answer]) => <details key={question} className="group rounded-2xl border border-slate-200 bg-white p-4 sm:p-5"><summary className="cursor-pointer list-none pr-8 text-sm font-semibold text-slate-800 marker:hidden focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-500">{question}<span className="float-right text-indigo-600 transition group-open:rotate-45">+</span></summary><p className="mt-3 max-w-3xl text-sm leading-6 text-slate-600">{answer}</p></details>)}
        </div>
      </div>
    </section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
