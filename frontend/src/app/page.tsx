"use client";
import Image from "next/image";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import { isStreLinkVisible, useStreVisibility } from "@/lib/streVisibility";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import PublicNoticeBoard from "@/components/PublicNoticeBoard";
import WebsiteTestimonials from "@/components/WebsiteTestimonials";
import PublicTicker from "@/components/PublicTicker";
import PublicOverview from "@/components/PublicOverview";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";
import { shortDate, usePublicNotices } from "@/lib/publicNotices";
import { streExamDateText } from "@/lib/stre";


export default function Home() {
  const { user } = useAuth();
  const streVisibility = useStreVisibility();
  const streServiceCount = 1 + Number(streVisibility.admitCard) + Number(streVisibility.candidatePortal) + Number(streVisibility.result);
  const streServiceCols = streServiceCount === 4 ? "md:grid-cols-2 xl:grid-cols-4" : streServiceCount === 3 ? "md:grid-cols-3" : streServiceCount === 2 ? "md:grid-cols-2" : "";
  const noticeData = usePublicNotices();
  return <main className="home-page home-landing overflow-hidden bg-white text-slate-900">
    <SiteHeader />
    <PublicTicker />

    <section id="overview" className="scroll-mt-32 relative isolate overflow-hidden bg-[#f8fafc] text-slate-900">
      <div className="absolute inset-0 -z-10 opacity-30" style={{ backgroundImage: "radial-gradient(#8795b8 0.7px, transparent 0.7px)", backgroundSize: "20px 20px" }} />
      <div className="home-hero__glow home-hero__glow--indigo absolute -left-40 top-[-180px] -z-10 h-[480px] w-[480px] rounded-full bg-indigo-300/25 blur-[100px]" />
      <div className="home-hero__glow home-hero__glow--cyan absolute right-[-140px] bottom-[-260px] -z-10 h-[550px] w-[550px] rounded-full bg-cyan-300/20 blur-[110px]" />
      <div className="mx-auto grid max-w-7xl items-center gap-8 px-4 py-9 sm:px-8 sm:py-14 lg:grid-cols-2 lg:py-16">
        <div className="animate-rise-in mx-auto w-full max-w-4xl text-center lg:text-left">
          <div className="home-hero__eyebrow inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/80 px-3.5 py-1.5 text-[11px] font-medium text-indigo-800 backdrop-blur-sm"><span className="h-1.5 w-1.5 rounded-full bg-cyan-600" />A smarter school operations platform</div>
          <h1 className="mx-auto mt-4 max-w-4xl text-[32px] font-semibold leading-[1.1] tracking-[-.04em] text-slate-900 sm:mt-6 sm:text-5xl lg:text-[50px] xl:text-[56px]">Every part of your school, <span className="home-hero__highlight bg-gradient-to-r from-indigo-700 via-sky-700 to-cyan-800 bg-clip-text text-transparent">working together.</span></h1>
          <p className="home-hero__description mx-auto mt-6 max-w-2xl text-sm leading-7 text-slate-700 sm:text-base">Bring academic setup, people, classes and examinations into one connected ERP. Give administrators, teachers and students a portal built around what they need to do.</p>
          <div className="mt-8 flex flex-wrap items-center justify-center lg:justify-start gap-3">
            <Link href={user ? "/dashboard" : "/login"} className="home-hero__primary inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-lg transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Go to your workspace" : "Sign in to your portal"}<Icon name="arrow" size={17} /></Link>
            <a href="#get-started" className="home-hero__secondary rounded-xl border border-slate-300 bg-white/45 px-5 py-3 text-sm font-medium text-slate-700 backdrop-blur-sm transition hover:bg-white/75">Explore the platform</a>
          </div>
          <div className="home-hero__proof mt-8 flex flex-wrap justify-center lg:justify-start gap-x-5 gap-y-2 text-[11px] text-slate-700">
            <span className="inline-flex items-center gap-1.5"><Icon name="users" size={14} /> Separate role based portals</span>
            <span className="inline-flex items-center gap-1.5"><Icon name="school" size={14} /> School scoped records</span>
            <span className="inline-flex items-center gap-1.5"><Icon name="exam" size={14} /> Exam to result workflow</span>
          </div>
        </div>
        <Image src="/oshitech/01-hero-dashboard.svg" alt="Illustration of the Oshitech school dashboard" width={1600} height={900} priority className="mx-auto w-full max-w-2xl rounded-2xl shadow-xl shadow-indigo-950/10 ring-1 ring-indigo-500/10" />
      </div>
    </section>

    <section id="get-started" aria-label="Get started" className="mx-auto max-w-[84rem] scroll-mt-32 px-4 pt-10 sm:px-8 sm:pt-14">
      <div className="grid gap-5 md:grid-cols-3">
        {[
          { title: "Teacher", image: "02-role-teacher", href: "/register/teacher", action: "Apply as a teacher", tone: "bg-indigo-600", description: "Find your school by name, then add your subjects and qualifications." },
          { title: "Student", image: "03-role-student", href: "/register/student", action: "Register as a student", tone: "bg-emerald-600", description: "Find your school by name and submit a student application." },
          { title: "STRE Exam", image: "04-role-stre-exam", href: "/stre", action: noticeData?.stre ? "Register for STRE" : "Explore STRE", tone: "bg-violet-600",
            description: noticeData?.stre ? `Exam on ${streExamDateText(shortDate(noticeData.stre.exam_date), noticeData.stre.exam_date_note)} · Registration closes ${shortDate(noticeData.stre.last_date)} · ${Number(noticeData.stre.fee) > 0 ? "₹" + Number(noticeData.stre.fee).toLocaleString("en-IN") : "Free"}` : "Student Talent Recognition Exam for Class 3 through post-graduation." },
        ].map((role) => (
          <Link key={role.href} href={role.href} className="public-info-card group flex flex-col overflow-hidden rounded-2xl border border-slate-200 shadow-sm transition-shadow first:[--card-hue:233] nth-2:[--card-hue:168] last:[--card-hue:42] hover:shadow-lg">
            <Image src={`/oshitech/${role.image}.svg`} alt="" width={800} height={600} className="aspect-[3/2] w-full object-cover" />
            <div className="flex flex-1 flex-col p-5">
              <h2 className="text-xl font-semibold tracking-tight text-slate-900">{role.title}</h2>
              <p className="mb-5 mt-2 text-sm leading-6 text-slate-600">{role.description}</p>
              <span className={`mt-auto flex items-center justify-between gap-2 rounded-xl px-4 py-3 text-sm font-semibold text-white ${role.tone}`}>{role.action}<Icon name="arrow" size={16} className="transition-transform group-hover:translate-x-1" /></span>
            </div>
          </Link>
        ))}
      </div>
      <nav aria-labelledby="stre-services" className="mt-10">
        <h2 id="stre-services" className="mb-5 text-center text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Already registered for STRE?</h2>
        <div className={`grid gap-5 ${streServiceCols}`}>
          {[
            { title: "Check status", image: "13-stre-icon-check-status", href: "/stre/status", action: "Track application", tone: "bg-blue-700", description: "Check your registration and payment status." },
            { title: "Admit card", image: "14-stre-icon-admit-card", href: "/stre/admit-card", action: "Get admit card", tone: "bg-violet-700", description: "Download your admit card and review exam details." },
            { title: "Candidate portal", icon: "exam", href: "/stre/candidate/login", action: "Sign in to exam portal", tone: "bg-emerald-700", description: "Sign in to see your exam steps and take your online exam." },
            { title: "Results", image: "15-stre-icon-results", href: "/stre/result", action: "View results", tone: "bg-orange-700", description: "View your score once results are published." },
          ].filter((service) => isStreLinkVisible(service.href, streVisibility)).map((service) => (
            <Link key={service.href} href={service.href} className={`public-info-card group flex flex-col rounded-2xl border border-slate-200 p-5 shadow-sm transition-shadow ${streServiceCount === 1 ? "sm:flex-row sm:items-center sm:gap-6 sm:p-6" : ""} first:[--card-hue:207] [&:nth-child(2)]:[--card-hue:258] [&:nth-child(3)]:[--card-hue:160] last:[--card-hue:35] hover:shadow-lg`}>
              <div className={`mb-5 flex items-center gap-4 ${streServiceCount === 1 ? "sm:mb-0 sm:flex-1" : "md:flex-col md:items-start lg:flex-row lg:items-center"}`}>
                {"image" in service && service.image
                  ? <Image src={`/oshitech/${service.image}.svg`} width={80} height={80} alt="" className="w-16 shrink-0 xl:w-20" />
                  : <span aria-hidden="true" className="grid h-16 w-16 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-emerald-400 to-teal-600 text-white shadow-md xl:h-20 xl:w-20"><Icon name={"icon" in service && service.icon ? service.icon : "exam"} size={30} /></span>}
                <div>
                  <h3 className="text-xl font-semibold tracking-tight text-slate-900">{service.title}</h3>
                  <p className="mt-1 text-sm leading-6 text-slate-600">{service.description}</p>
                </div>
              </div>
              <span className={`mt-auto flex items-center justify-between gap-2 rounded-xl px-4 py-3 text-sm font-semibold text-white ${service.tone} ${streServiceCount === 1 ? "sm:mt-0 sm:min-w-56 sm:shrink-0" : ""}`}>
                {service.action}<Icon name="arrow" size={16} className="transition-transform group-hover:translate-x-1" />
              </span>
            </Link>
          ))}
        </div>
      </nav>
    </section>

    <PublicOverview />

    <PublicNoticeBoard preview />

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="mx-auto max-w-7xl">
      <div className="mx-auto max-w-2xl text-center">
        <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">What we offer</p>
        <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Everything your school needs, in one place.</h2>
      </div>
      <div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-5 sm:max-lg:[&>article:last-child]:col-span-2">
        {[
          ["Educational ERP and digital platforms", "05-icon-erp-school", "bg-indigo-50 text-indigo-700"],
          ["Student talent identification through STRE", "06-icon-stre-trophy", "bg-emerald-50 text-emerald-700"],
          ["Technical and vocational training", "07-icon-vocational-training", "bg-sky-50 text-sky-700"],
          ["Website and software development", "08-icon-web-development", "bg-amber-50 text-amber-700"],
          ["Digital and technology-enabled solutions", "09-icon-digital-solutions", "bg-rose-50 text-rose-700"],
        ].map(([title, icon, tone]) => (
          <article key={title} className={`public-info-card rounded-2xl border border-slate-200/60 ${tone} p-5 sm:p-6`}>
            <Image src={`/oshitech/${icon}.svg`} alt="" width={56} height={56} />
            <h3 className="mt-4 text-sm font-semibold text-slate-900">{title}</h3>
          </article>
        ))}
      </div>
      {/* Price range for now; per-service prices will be added later. */}
      <p className="mx-auto mt-6 w-fit rounded-full border border-indigo-100 bg-indigo-50 px-5 py-2 text-center text-sm text-slate-700">
        All services start from <span className="font-semibold text-indigo-700">₹2,000</span> and go up to approximately <span className="font-semibold text-indigo-700">₹10,000</span>.{" "}
        <Link href="/contact" className="font-semibold text-indigo-700 underline-offset-2 hover:underline">Contact us for a quote</Link>
      </p>
    </div></section>

    <WebsiteTestimonials />

    <section className="px-4 py-10 sm:px-8 sm:py-14">
      <div className="relative isolate mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-[#3c328f] text-white md:grid md:items-center">
        <Image src="/oshitech/12-cta-banner.svg" alt="" width={1600} height={500} className="col-start-1 row-start-1 -z-10 w-full self-end max-md:hidden md:max-lg:[mask-image:linear-gradient(transparent,black_12%)]" />
        <div className="col-start-1 row-start-1 px-6 pt-9 md:w-[53%] md:py-8 lg:px-12 lg:py-10 xl:py-12">
          <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2>
          <p className="mt-3 text-sm leading-6 text-indigo-100">Sign in to your portal or book a demo for your school.</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href="/demo" className="rounded-xl bg-white px-5 py-3 text-sm font-semibold text-indigo-800 hover:bg-indigo-50">Book a free demo</Link>
            <Link href={user ? "/dashboard" : "/login"} className="inline-flex items-center gap-2 rounded-xl border border-white/60 px-5 py-3 text-sm font-semibold hover:bg-white/10">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link>
          </div>
        </div>
        <div className="mt-4 overflow-hidden md:hidden">
          <Image src="/oshitech/12-cta-banner.svg" alt="" width={1600} height={500} className="w-[190%] max-w-none -translate-x-[47%]" />
        </div>
      </div>
    </section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
