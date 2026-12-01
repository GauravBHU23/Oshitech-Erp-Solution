"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import PublicTicker from "@/components/PublicTicker";
import PublicNoticeBoard from "@/components/PublicNoticeBoard";
import TeacherDirectory from "@/components/TeacherDirectory";
import PublicOverview from "@/components/PublicOverview";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";

const modules = [
  { n: "01", icon: "book", title: "Academic foundation", text: "Set academic years, courses, subjects and classrooms in one connected structure." },
  { n: "02", icon: "users", title: "People & profiles", text: "Keep teacher and student records organized, with role based access to the right information." },
  { n: "03", icon: "classroom", title: "Teaching assignments", text: "Connect teachers with their classes and subjects so their workspace stays focused." },
  { n: "04", icon: "calendar", title: "Examination planning", text: "Create exams and subject schedules with dates, timings, venues and marks." },
  { n: "05", icon: "ticket", title: "Admit cards & QR", text: "Generate student admit cards with exam details and a QR code for verification." },
  { n: "06", icon: "chart", title: "Results & report cards", text: "Enter a whole class's marks at once, publish with a lock, and print report cards with grade and rank." },
  { n: "07", icon: "calendarCheck", title: "Daily attendance", text: "Teachers mark class attendance in one tap; students and admins see monthly percentages." },
  { n: "08", icon: "idcard", title: "ID cards with QR", text: "An identity card is issued automatically on admission, ready to print and verify by QR." },
];
const portals = [
  { icon: "settings", title: "School administrator", text: "Set up academic records, manage staff and students, plan exams and review school activity.", tone: "bg-indigo-50 text-indigo-700" },
  { icon: "teacher", title: "Teacher", text: "See assigned classes and students, check exam details and enter marks for assigned subjects.", tone: "bg-sky-50 text-sky-700" },
  { icon: "ticket", title: "Exam controller", text: "Coordinate exams, subject schedules, admit cards and the result publishing process.", tone: "bg-amber-50 text-amber-700" },
  { icon: "student", title: "Student", text: "Find your profile, exam timetable, personal admit cards and published results.", tone: "bg-emerald-50 text-emerald-700" },
  { icon: "users", title: "Parent", text: "View linked children’s attendance, school notices and published results.", tone: "bg-rose-50 text-rose-700" },
  { icon: "school", title: "Platform administrator", text: "Manage school workspaces and review platform level audit activity.", tone: "bg-violet-50 text-violet-700" },
];
const loginPortals = [
  { title: "School Admin Portal", href: "/login/school-admin", icon: "settings", tone: "bg-indigo-50 text-indigo-700" },
  { title: "Super Admin Portal", href: "/login/super-admin", icon: "shield", tone: "bg-violet-50 text-violet-700" },
  { title: "Teacher Admin Portal", href: "/login/teacher", icon: "teacher", tone: "bg-sky-50 text-sky-700" },
  { title: "Exam Controller Admin Portal", href: "/login/exam-controller", icon: "ticket", tone: "bg-amber-50 text-amber-700" },
  { title: "Student Login Portal", href: "/login/student", icon: "student", tone: "bg-emerald-50 text-emerald-700" },
  { title: "Parent Login Portal", href: "/login/parent", icon: "users", tone: "bg-rose-50 text-rose-700" },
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
            <a href="#platform" className="home-hero__secondary rounded-xl border border-slate-300 bg-white/45 px-5 py-3 text-sm font-medium text-slate-700 backdrop-blur-sm transition hover:bg-white/75">Explore the platform</a>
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

    <PublicNoticeBoard />

    <section id="platform" className="scroll-mt-32 bg-[#f8f9fc] px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">The platform</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">The everyday work of a school, connected.</h2><p className="mt-4 text-sm leading-6 text-slate-500 sm:text-base">A clear structure for academic records and exams, with each person working from their own portal.</p></div><div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{modules.map((m) => <article key={m.n} className="group rounded-2xl border border-slate-200/80 bg-white p-5 transition hover:-translate-y-1 hover:border-indigo-200 hover:shadow-xl hover:shadow-indigo-100/50 sm:p-6"><div className="flex items-center justify-between"><span className="grid h-11 w-11 place-items-center rounded-xl bg-indigo-50 text-indigo-700 transition group-hover:bg-indigo-600 group-hover:text-white"><Icon name={m.icon} /></span><span className="text-xs font-semibold tracking-widest text-slate-300">{m.n}</span></div><h3 className="mt-5 text-base font-semibold text-slate-900">{m.title}</h3><p className="mt-2 text-sm leading-6 text-slate-500">{m.text}</p></article>)}</div></div></section>

    <section id="portals" className="scroll-mt-32 px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">One ERP · focused portals</p><h2 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">Everyone sees what they need. Nothing extra.</h2></div><p className="max-w-md text-sm leading-6 text-slate-500">Role based access helps keep school records in the right hands, while common workflows stay connected.</p></div><div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{portals.map((p) => <article key={p.title} className="flex gap-4 rounded-2xl border border-slate-200/80 p-5 sm:p-6"><span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${p.tone}`}><Icon name={p.icon} /></span><div><h3 className="text-sm font-semibold text-slate-900">{p.title}</h3><p className="mt-2 text-xs leading-5 text-slate-500 sm:text-sm">{p.text}</p></div></article>)}</div></div></section>

    <section id="faq" className="scroll-mt-32 bg-slate-50 px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-4xl">
        <div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Help and answers</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Frequently asked questions</h2><p className="mt-3 text-sm leading-6 text-slate-500">Quick answers about registration, sign-in and school access.</p></div>
        <div className="mt-7 space-y-3">
          {[
            ["How does student or teacher registration get approved?", "The school reviews each registration. The account can sign in after the school approves it and assigns the required school details."],
            ["Will a student receive a roll number automatically?", "The school system generates the roll number when the student is admitted or placed, following that school’s setup."],
            ["When can students see exam results?", "Students can see results after the school publishes them. Draft or unpublished marks stay private."],
            ["How does a parent get Parent Login Portal access?", "The school admin creates or links the parent account to the child. Parents only see children explicitly linked to their account."],
            ["What should I do if I cannot sign in?", "Use the forgot-password option or contact the school office. School staff can check the account approval and portal role."],
          ].map(([question, answer]) => <details key={question} className="group rounded-2xl border border-slate-200 bg-white p-4 sm:p-5"><summary className="cursor-pointer list-none pr-8 text-sm font-semibold text-slate-800 marker:hidden focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-500">{question}<span className="float-right text-indigo-600 transition group-open:rotate-45">+</span></summary><p className="mt-3 max-w-3xl text-sm leading-6 text-slate-600">{answer}</p></details>)}
        </div>
      </div>
    </section>

    <section id="about" className="scroll-mt-32 bg-slate-50 px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <div className="grid gap-8 lg:grid-cols-[.85fr_1.15fr] lg:items-end">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">About Oshitech</p>
            <h2 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              Education workflows, connected in one place.
            </h2>
          </div>
          <p className="max-w-2xl text-sm leading-6 text-slate-600">
            Oshitech Education ERP brings school operations, learning workflows, and exam services together through clear, role-based portals for school administrators, teachers, students, and exam teams.
          </p>
        </div>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[
            ["Connected school workflows", "Manage academic operations and school records through one shared platform."],
            ["Purpose-built portals", "Give administrators, teachers, students, and exam teams the views and tools relevant to their role."],
            ["Clear application journeys", "Students and teachers can apply online, with school review and approval built into the process."],
          ].map(([title, text]) => (
            <article key={title} className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
              <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">{text}</p>
            </article>
          ))}
        </div>
      </div>
    </section>

    <TeacherDirectory />

    <section id="security" className="scroll-mt-32 bg-[#f8f9fc] px-4 py-10 text-slate-900 sm:px-8 sm:py-14"><div className="mx-auto grid max-w-7xl gap-10 lg:grid-cols-[.8fr_1.2fr] lg:items-center"><div><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Built for responsible access</p><h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">School records stay in the right workspace.</h2><p className="mt-4 max-w-lg text-sm leading-6 text-slate-600">Oshitech keeps portal access tied to each person&apos;s role and school. Student and teacher applications are reviewed by the school admin; profiles stay inactive until approved and placed.</p><Link href={user ? "/dashboard" : "/login"} className="mt-6 inline-flex items-center gap-2 rounded-xl bg-[#20274a] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700">{user ? "Open your workspace" : "Choose your portal"}<Icon name="arrow" size={16} /></Link></div><div className="grid gap-3 sm:grid-cols-2">{[["shield", "School scoped records", "School data is separated so each school works inside its own workspace."], ["lock", "Protected sign in", "Secure session cookies and request protection help safeguard portal access."], ["users", "Role based access", "Admin, teacher, student and exam controller have separate views and permissions."], ["chart", "Change history", "Important record changes and exam result actions are recorded for review."]].map(([icon, title, body]) => <article key={title} className="rounded-2xl border border-slate-200 bg-white p-5"><span className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-100 text-indigo-700"><Icon name={icon} size={19} /></span><h3 className="mt-4 text-sm font-semibold">{title}</h3><p className="mt-2 text-xs leading-5 text-slate-600">{body}</p></article>)}</div></div></section>

    <section id="workflow" className="scroll-mt-32 bg-[#f8f9fc] px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl"><div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">A connected workflow</p><h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">From academic setup to published results.</h2><p className="mt-4 text-sm leading-6 text-slate-500">The structure you create is used across classrooms, exams and student services.</p></div><div className="mt-7 grid gap-3 md:grid-cols-4">{[["01", "Set up academics", "Create the year, courses, subjects and classrooms."], ["02", "Add your people", "Create teacher and student profiles, then assign teaching responsibilities."], ["03", "Plan examinations", "Create exams, add subject schedules and generate admit cards."], ["04", "Enter & publish results", "Record marks, review results and publish them when ready."]].map(([n, t, d], i) => <div key={n} className="relative rounded-2xl border border-slate-200 bg-white p-5"><div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-full bg-[#20274a] text-xs font-semibold text-white">{n}</span>{i < 3 && <span className="hidden flex-1 border-t border-dashed border-slate-300 md:block" />}</div><h3 className="mt-5 text-sm font-semibold text-slate-900">{t}</h3><p className="mt-2 text-xs leading-5 text-slate-500">{d}</p></div>)}</div></div></section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-[#20274a] px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
