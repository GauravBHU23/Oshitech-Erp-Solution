"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";
import WhatsAppFloatingButton from "@/components/WhatsAppFloatingButton";
import LiveChatWidget from "@/components/LiveChatWidget";

export default function AboutPage() {
  const { user } = useAuth();
  return <main className="overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    <section className="px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-7xl">
        <div className="grid gap-8 lg:grid-cols-[.85fr_1.15fr] lg:items-end">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">About Oshitech</p>
            <h1 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              Education workflows, connected in one place.
            </h1>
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

    <section className="bg-slate-50 px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto max-w-4xl">
        <div className="mx-auto max-w-2xl text-center"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Help and answers</p><h2 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Frequently asked questions</h2><p className="mt-3 text-sm leading-6 text-slate-500">Quick answers about admission, sign-in and school access.</p></div>
        <div className="mt-7 space-y-3">
          {[
            ["How does a student admission or teacher application get approved?", "The school reviews each application. The account can sign in after the school approves it and assigns the required school details."],
            ["Will a student receive a roll number automatically?", "The school system generates the roll number when the student is admitted or placed, following that school's setup."],
            ["When can students see exam results?", "Students can see results after the school publishes them. Draft or unpublished marks stay private."],
            ["How does a parent get Parent Login Portal access?", "The school admin creates or links the parent account to the child. Parents only see children explicitly linked to their account."],
            ["What should I do if I cannot sign in?", "Use the forgot-password option or contact the school office. School staff can check the account approval and portal role."],
          ].map(([question, answer]) => <details key={question} className="group rounded-2xl border border-slate-200 bg-white p-4 sm:p-5"><summary className="cursor-pointer list-none pr-8 text-sm font-semibold text-slate-800 marker:hidden focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-500">{question}<span className="float-right text-indigo-600 transition group-open:rotate-45">+</span></summary><p className="mt-3 max-w-3xl text-sm leading-6 text-slate-600">{answer}</p></details>)}
        </div>
      </div>
    </section>

    <section className="px-4 py-10 sm:px-8 sm:py-14"><div className="home-cta mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-gradient-to-r from-indigo-50 via-white to-cyan-50 px-6 py-10 text-slate-900 sm:px-10 sm:py-12"><div className="flex flex-col justify-between gap-7 md:flex-row md:items-center"><div className="max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-700">Oshitech Education ERP</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your school operations into one clear workspace.</h2><p className="mt-3 text-sm leading-6 text-slate-600">Sign in to continue to your role based portal for school, teaching, examinations or student services.</p></div><Link href={user ? "/dashboard" : "/login"} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-[#20274a] px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-indigo-700">{user ? "Open dashboard" : "Go to portal login"}<Icon name="arrow" size={16} /></Link></div></div></section>

    <MarketingFooter />
    <LiveChatWidget />
    <WhatsAppFloatingButton />
  </main>;
}
