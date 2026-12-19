"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";
import MentorShowcase from "@/components/MentorShowcase";
import TeacherDirectory from "@/components/TeacherDirectory";
import Image from "next/image";
import SchoolGallery from "@/components/SchoolGallery";
import styles from "@/components/About.module.css";

const areas = [
  ["05-icon-erp-school", "School management", "Schools can manage classes, attendance, exams and results in one place."],
  ["06-icon-stre-trophy", "Talent recognition", "STRE gives students a chance to compete at their own academic level."],
  ["07-icon-vocational-training", "Vocational training", "Students practise technical skills through guided activities and projects."],
  ["08-icon-web-development", "Web and software development", "We build websites and applications for educational institutions."],
  ["09-icon-digital-solutions", "Digital services", "We help institutions move everyday tasks such as registration and reporting online."],
];

export default function AboutPage() {
  const { user } = useAuth();
  return <>
    <SiteHeader />
    <main className={`home-page ${styles.page}`}>

    <div className={styles.band}>
      <section className={styles.hero}>
        <div>
          <p className={styles.kicker}>About Oshitech</p>
          <h1>Technology for schools. <span>Opportunities for students.</span></h1>
          <p className={styles.copy}>Oshitech helps teachers and schools manage learning, from the first day of class to the final report card. Through STRE and practical training, students can discover their strengths and learn new skills.</p>
          <div className={styles.actions}>
            <Link href="/stre/about">Explore STRE <Icon name="arrow" size={16} /></Link>
            <a href="#gallery">View gallery</a>
          </div>
        </div>
        <Image priority src="/oshitech/gallery/g8-group-photo.svg" width={800} height={600} alt="Students celebrating graduation" />
      </section>
    </div>
    <section className={styles.section}>
      <p className={styles.kicker}>What we do</p>
      <h2 className={styles.heading}>From school management to skills training</h2>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {areas.map(([image, title, description]) => (
          <article key={title} className={styles.panel}>
            <Image src={`/oshitech/${image}.svg`} width={46} height={46} alt="" className="mb-4" />
            <h3>{title}</h3><p>{description}</p>
          </article>
        ))}
        <article className={styles.panel}>
          <Image src="/oshitech/02-role-teacher.svg" alt="" width={96} height={72} className="mb-4 rounded-xl" />
          <h3>See Oshitech in action</h3>
          <div className={styles.actions}><Link href="/demo">Book a demo</Link><a href="#overview-video">Watch video</a></div>
        </article>
      </div>
    </section>

    <SchoolGallery />

    <MentorShowcase />
    <TeacherDirectory />

    <section id="overview-video" className={styles.section}>
      <div className="mx-auto max-w-5xl">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">See it in action</p>
          <h2 className={styles.heading}>A tour of Oshitech</h2>
          <p className="mt-3 text-sm leading-6 text-slate-500">A short walkthrough of how Oshitech brings school operations into one platform.</p>
        </div>
        <div className="mt-7 overflow-hidden rounded-2xl border border-slate-200 bg-black shadow-sm">
          <video
            className="aspect-video w-full"
            controls
            playsInline
            preload="none"
            poster="/video/oshitech-college-overview-poster.jpg"
          >
            <source src="/video/oshitech-college-overview.mp4" type="video/mp4" />
          </video>
        </div>
      </div>
    </section>

    <section className="bg-slate-50 px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-4xl">
        <div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Help and answers</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Frequently asked questions</h2><p className="mt-3 text-sm leading-6 text-slate-500">Quick answers about student registration, sign-in and school access.</p></div>
        <div className="mt-7 space-y-3">
          {[
            ["How does a student or teacher application get approved?", "The school reviews each application. The account can sign in after the school approves it and assigns the required school details."],
            ["Will a student receive a roll number automatically?", "The school system generates the roll number when the student is admitted or placed, following that school's setup."],
            ["When can students see exam results?", "Students can see results after the school publishes them. Draft or unpublished marks stay private."],
            ["How does a parent get Parent Portal access?", "The school admin creates or links the parent account to the child. Parents only see children explicitly linked to their account."],
            ["What should I do if I cannot sign in?", "Use the forgot-password option or contact the school office. School staff can check the account approval and portal role."],
          ].map(([question, answer]) => <details key={question} className="public-info-card [--card-start:332] group rounded-2xl border border-slate-200 p-4 sm:p-5"><summary className="cursor-pointer list-none pr-8 text-sm font-semibold text-slate-800 marker:hidden focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-500">{question}<span className="float-right text-indigo-600 transition group-open:rotate-45">+</span></summary><p className="mt-3 max-w-3xl text-sm leading-6 text-slate-600">{answer}</p></details>)}
        </div>
      </div>
    </section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-[#20274a] px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    </main>
    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </>;
}
