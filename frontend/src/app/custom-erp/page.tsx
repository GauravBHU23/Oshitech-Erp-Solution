import type { Metadata } from "next";
import Link from "next/link";
import Icon from "@/components/Icon";
import MarketingFooter from "@/components/MarketingFooter";
import ProjectEnquiryForm from "@/components/ProjectEnquiryForm";
import SiteHeader from "@/components/SiteHeader";

export const metadata: Metadata = {
  title: "Custom ERP development | Oshitech",
  description: "Tell Oshitech what ERP or software your school, college, coaching or business needs. Share your requirement and our team will contact you.",
};

const INDUSTRIES = [
  ["school", "Schools"], ["book", "Colleges"], ["teacher", "Coaching"], ["wallet", "Shops & retail"],
  ["layers", "Factories"], ["shield", "Hospitals"], ["users", "Offices & NGOs"],
] as const;

const BUILDS = [
  { icon: "school", title: "Education ERP", text: "For schools, colleges and coaching institutes.", points: ["Admissions & student records", "Fees with online payment", "Exams, admit cards & results"], tone: "from-indigo-500 to-blue-500", soft: "bg-indigo-50 text-indigo-700" },
  { icon: "wallet", title: "Business ERP", text: "For shops, traders, distributors and factories.", points: ["Sales & GST billing", "Purchase & vendors", "Stock in every location"], tone: "from-amber-500 to-orange-500", soft: "bg-amber-50 text-amber-700" },
  { icon: "users", title: "HR & payroll", text: "For any team that pays salaries every month.", points: ["Staff records & documents", "Attendance & leave", "Salary slips"], tone: "from-emerald-500 to-teal-500", soft: "bg-emerald-50 text-emerald-700" },
  { icon: "chart", title: "Reports & dashboards", text: "The numbers you check every day, without Excel.", points: ["Daily and monthly reports", "PDF and Excel export", "Role-wise dashboards"], tone: "from-sky-500 to-cyan-500", soft: "bg-sky-50 text-sky-700" },
  { icon: "settings", title: "Custom modules", text: "Your own process, built the way you work.", points: ["Your forms and approvals", "Roles and permissions", "Email and SMS alerts"], tone: "from-violet-500 to-fuchsia-500", soft: "bg-violet-50 text-violet-700" },
  { icon: "idcard", title: "Website & mobile app", text: "A public face connected to the same data.", points: ["Website with online forms", "Portals for every user", "Works on phone and computer"], tone: "from-rose-500 to-pink-500", soft: "bg-rose-50 text-rose-700" },
] as const;

const STEPS = [
  ["pencil", "Share your requirement", "Fill the form below. Tell us what you do today and what should change."],
  ["clock", "We call you", "Our team studies it and contacts you by phone or email to understand the details."],
  ["ticket", "Plan and quote", "You get the scope, modules, timeline and price in writing before any work starts."],
  ["settings", "Build and test", "We build in stages and show you each part, so changes are easy."],
  ["check", "Launch and training", "We set it up with your data, train your staff and stay for support."],
] as const;

const WHY = [
  ["award", "Built by the Oshitech ERP team", "The same team that builds and runs Oshitech Education ERP, with portals, online payments, exams and reports."],
  ["shield", "Security built in", "Role-based logins, email OTP for admin sign-in and a record of who signed in from where."],
  ["home", "A local team you can meet", "We work from Atal Incubation Centre, BHU, Varanasi, so you can talk to us in person."],
  ["idcard", "Works on every screen", "Every page is made for phones as well as computers, so your staff can use it anywhere."],
] as const;

const FAQ = [
  ["How much will it cost?", "It depends on the modules, the number of users and how much is custom. After our call you get a written quote, and nothing starts until you agree to it."],
  ["How long does it take?", "It depends on the size of the project. Bigger projects are built in stages, and the timeline for yours is part of the written plan."],
  ["Can you customise Oshitech ERP instead of building from zero?", "Yes. If your need is close to what Oshitech ERP already does, customising it is usually faster and cheaper. Choose that option in the form."],
  ["We already use software. Can you add to it?", "Often yes. Tell us what you use today in the form, and we will tell you honestly whether adding to it or replacing it makes more sense."],
  ["Who owns the data?", "Your data is yours. Where it is stored and how you can export it are discussed and written into the plan."],
  ["Will you train our staff?", "Staff training and support after launch are discussed with you and included in the plan."],
] as const;

export default function CustomErpPage() {
  return <main className="home-page min-h-screen overflow-hidden bg-white text-slate-900">
    <SiteHeader />

    {/* Hero */}
    <section className="relative isolate overflow-hidden bg-[#f4f7ff] px-4 py-12 sm:px-8 sm:py-16">
      <div aria-hidden="true" className="absolute -left-28 -top-24 -z-10 h-96 w-96 rounded-full bg-indigo-300/30 blur-[110px]" />
      <div aria-hidden="true" className="absolute -right-24 bottom-0 -z-10 h-96 w-96 rounded-full bg-amber-200/40 blur-[110px]" />
      <div className="mx-auto grid max-w-7xl items-center gap-12 lg:grid-cols-[1.05fr_.95fr]">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/80 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[.16em] text-indigo-700 shadow-sm"><span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />Custom ERP development</span>
          <h1 className="mt-5 text-4xl font-semibold leading-[1.1] tracking-[-.035em] text-slate-950 sm:text-5xl">Need an ERP for your work?<br /><span className="bg-gradient-to-r from-indigo-700 via-sky-600 to-cyan-600 bg-clip-text text-transparent">Tell us, we will build it.</span></h1>
          <p className="mt-5 max-w-xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">School, college, coaching, shop, factory or office: share what you need, even if it is not on our site yet. We understand your work first, then plan the right software for it.</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <a href="#project-form" className="btn-primary inline-flex items-center !px-6 !py-3.5 text-base shadow-lg shadow-indigo-200">Share your requirement<Icon name="arrow" className="ml-2" size={17} /></a>
            <Link href="/demo" className="btn-ghost inline-flex items-center !px-6 !py-3.5 text-base">See our ERP demo</Link>
          </div>
          <ul className="mt-8 flex flex-wrap gap-2" aria-label="Who we build for">
            {INDUSTRIES.map(([icon, label]) => <li key={label} className="inline-flex items-center gap-1.5 rounded-full border border-white bg-white/80 px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm"><Icon name={icon} size={13} className="text-indigo-600" />{label}</li>)}
          </ul>
        </div>

        {/* Illustration: a sketch of an ERP screen, not real data */}
        <div aria-hidden="true" className="relative mx-auto w-full max-w-lg">
          <div className="absolute -inset-4 -z-10 rounded-[36px] bg-gradient-to-br from-indigo-200/60 via-white to-cyan-200/60 blur-xl" />
          <div className="overflow-hidden rounded-[26px] border border-white bg-white shadow-2xl shadow-indigo-200/60">
            <div className="flex items-center gap-1.5 border-b border-slate-100 bg-slate-50 px-4 py-3"><span className="h-2.5 w-2.5 rounded-full bg-rose-400" /><span className="h-2.5 w-2.5 rounded-full bg-amber-400" /><span className="h-2.5 w-2.5 rounded-full bg-emerald-400" /><span className="ml-3 h-4 w-40 rounded-full bg-slate-200" /></div>
            <div className="grid grid-cols-[88px_1fr]">
              <div className="space-y-2 border-r border-slate-100 bg-slate-50/60 p-3">
                {["home", "users", "wallet", "chart", "settings"].map((i, n) => <div key={i} className={`flex items-center gap-1.5 rounded-lg px-2 py-1.5 ${n === 0 ? "bg-indigo-600 text-white" : "text-slate-400"}`}><Icon name={i} size={13} /><span className={`h-1.5 flex-1 rounded-full ${n === 0 ? "bg-white/70" : "bg-slate-200"}`} /></div>)}
              </div>
              <div className="space-y-3 p-4">
                <div className="grid grid-cols-3 gap-2">
                  {[["bg-indigo-50", "bg-indigo-500"], ["bg-emerald-50", "bg-emerald-500"], ["bg-amber-50", "bg-amber-500"]].map(([bg, bar]) => <div key={bar} className={`rounded-xl ${bg} p-2.5`}><span className={`block h-1.5 w-8 rounded-full ${bar}`} /><span className="mt-2 block h-3 w-12 rounded bg-slate-300/70" /></div>)}
                </div>
                <div className="flex h-28 items-end gap-1.5 rounded-xl border border-slate-100 p-3">
                  {[40, 62, 48, 75, 58, 88, 70, 95].map((h, n) => <span key={n} className="flex-1 rounded-t-md bg-gradient-to-t from-indigo-500 to-sky-400" style={{ height: `${h}%` }} />)}
                </div>
                {[0, 1, 2].map((r) => <div key={r} className="flex items-center gap-2 rounded-lg border border-slate-100 px-2.5 py-2"><span className="h-5 w-5 rounded-full bg-slate-200" /><span className="h-1.5 flex-1 rounded-full bg-slate-200" /><span className={`h-4 w-12 rounded-full ${r === 1 ? "bg-amber-100" : "bg-emerald-100"}`} /></div>)}
              </div>
            </div>
          </div>
          <div className="absolute -bottom-5 -left-4 hidden items-center gap-2 rounded-2xl border border-white bg-white px-3.5 py-2.5 text-xs font-semibold text-slate-700 shadow-xl sm:flex"><span className="grid h-8 w-8 place-items-center rounded-xl bg-emerald-50 text-emerald-600"><Icon name="check" size={16} /></span>Made for your process</div>
          <div className="absolute -right-3 -top-4 hidden items-center gap-2 rounded-2xl border border-white bg-white px-3.5 py-2.5 text-xs font-semibold text-slate-700 shadow-xl sm:flex"><span className="grid h-8 w-8 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Icon name="shield" size={16} /></span>Secure logins</div>
        </div>
      </div>
    </section>

    {/* What we build */}
    <section className="px-4 py-14 sm:px-8 sm:py-20">
      <div className="mx-auto max-w-7xl">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[.18em] text-indigo-600">What we build</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">Software shaped around your work</h2>
          <p className="mt-3 text-slate-600">Pick one, mix several, or describe something new. Every project is planned for your process.</p>
        </div>
        <ul className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {BUILDS.map((b) => <li key={b.title} className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition duration-300 hover:-translate-y-1 hover:border-transparent hover:shadow-xl hover:shadow-slate-200/80">
            <span className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${b.tone}`} />
            <span className={`grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br ${b.tone} text-white shadow-md`}><Icon name={b.icon} size={21} /></span>
            <h3 className="mt-4 text-lg font-semibold text-slate-900">{b.title}</h3>
            <p className="mt-1 text-sm leading-6 text-slate-600">{b.text}</p>
            <ul className="mt-4 space-y-2">
              {b.points.map((p) => <li key={p} className="flex items-center gap-2 text-sm text-slate-700"><span className={`grid h-5 w-5 shrink-0 place-items-center rounded-full ${b.soft}`}><Icon name="check" size={11} /></span>{p}</li>)}
            </ul>
          </li>)}
        </ul>
      </div>
    </section>

    {/* How it works */}
    <section className="bg-slate-50 px-4 py-14 sm:px-8 sm:py-20">
      <div className="mx-auto max-w-7xl">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[.18em] text-indigo-600">How it works</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">From your idea to working software</h2>
        </div>
        <ol className="relative mt-12 grid gap-6 md:grid-cols-5 md:gap-4">
          <span aria-hidden="true" className="absolute left-[10%] right-[10%] top-6 hidden h-0.5 bg-gradient-to-r from-indigo-200 via-indigo-400 to-emerald-300 md:block" />
          {STEPS.map(([icon, title, text], i) => <li key={title} className="relative flex gap-4 md:flex-col md:items-center md:text-center">
            <span className="relative z-10 grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-indigo-600 text-white shadow-lg shadow-indigo-200 ring-4 ring-slate-50"><Icon name={icon} size={19} /><span className="absolute -right-2 -top-2 grid h-6 w-6 place-items-center rounded-full bg-white text-[11px] font-bold text-indigo-700 shadow ring-1 ring-indigo-100">{i + 1}</span></span>
            <span className="md:mt-4"><b className="block text-base font-semibold text-slate-900">{title}</b><span className="mt-1 block text-sm leading-6 text-slate-600">{text}</span></span>
          </li>)}
        </ol>
      </div>
    </section>

    {/* Why Oshitech */}
    <section className="px-4 py-14 sm:px-8 sm:py-20">
      <div className="mx-auto grid max-w-7xl gap-10 lg:grid-cols-[.8fr_1.2fr] lg:items-center">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[.18em] text-indigo-600">Why Oshitech</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">A team that already runs a live ERP</h2>
          <p className="mt-3 leading-7 text-slate-600">Oshitech Education ERP is live on this website. Your project is built with the same experience: secure logins, online payments, PDF documents, email alerts and reports.</p>
          <Link href="/web-team" className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:text-indigo-900">Meet the team<Icon name="arrow" size={15} /></Link>
        </div>
        <ul className="grid gap-4 sm:grid-cols-2">
          {WHY.map(([icon, title, text]) => <li key={title} className="rounded-2xl border border-slate-200 bg-gradient-to-br from-white to-slate-50 p-5">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Icon name={icon} size={18} /></span>
            <b className="mt-3 block font-semibold text-slate-900">{title}</b>
            <span className="mt-1 block text-sm leading-6 text-slate-600">{text}</span>
          </li>)}
        </ul>
      </div>
    </section>

    {/* Form */}
    <section id="project-form" className="relative isolate scroll-mt-20 overflow-hidden bg-[#f4f7ff] px-4 py-14 text-slate-900 sm:px-8 sm:py-20">
      <div aria-hidden="true" className="absolute -left-32 top-10 -z-10 h-96 w-96 rounded-full bg-indigo-300/30 blur-[120px]" />
      <div aria-hidden="true" className="absolute -right-32 bottom-0 -z-10 h-96 w-96 rounded-full bg-cyan-200/40 blur-[120px]" />
      <div className="mx-auto grid max-w-7xl gap-10 lg:grid-cols-[.7fr_1.3fr]">
        <div className="lg:sticky lg:top-24 lg:self-start">
          <p className="text-xs font-semibold uppercase tracking-[.18em] text-indigo-600">Start here</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">Tell us about your project</h2>
          <p className="mt-3 leading-7 text-slate-600">No technical words needed. Write in simple language, in English or Hindi, what you want the software to do.</p>
          <ul className="mt-6 space-y-4 text-sm text-slate-700">
            {[
              ["ticket", "You get a reference number and a tracking link."],
              ["bell", "Our replies appear on the tracking page, and you can chat there."],
              ["check", "Sending an enquiry costs nothing and does not commit you to anything."],
            ].map(([icon, text]) => <li key={text} className="flex gap-3"><span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-indigo-50 text-indigo-600"><Icon name={icon} size={15} /></span><span className="pt-1.5">{text}</span></li>)}
          </ul>
          <div className="mt-8 flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-600 shadow-sm"><img src="/logo-oshitech-96.png" alt="" aria-hidden="true" className="h-10 w-10 shrink-0 rounded-full bg-white object-contain" /><span>Have a general question instead? <Link href="/contact" className="font-semibold text-indigo-700 hover:text-indigo-900">Contact us</Link>. Atal Incubation Centre, BHU, Varanasi.</span></div>
        </div>
        <div className="rounded-[26px] border border-indigo-100 bg-white p-5 text-slate-900 shadow-xl shadow-indigo-100/60 sm:p-8"><ProjectEnquiryForm /></div>
      </div>
    </section>

    {/* FAQ */}
    <section className="px-4 py-14 sm:px-8 sm:py-20">
      <div className="mx-auto max-w-3xl">
        <div className="text-center">
          <p className="text-xs font-semibold uppercase tracking-[.18em] text-indigo-600">Questions</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">Before you ask</h2>
        </div>
        <div className="mt-8 space-y-3">
          {FAQ.map(([q, a]) => <details key={q} className="group rounded-2xl border border-slate-200 bg-white px-5 py-4 open:shadow-md">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold text-slate-900">{q}<span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-500 transition group-open:rotate-45 group-open:bg-indigo-600 group-open:text-white"><Icon name="plus" size={14} /></span></summary>
            <p className="mt-3 text-sm leading-6 text-slate-600">{a}</p>
          </details>)}
        </div>
        <div className="mt-10 text-center"><a href="#project-form" className="btn-primary inline-flex items-center !px-6 !py-3.5">Share your requirement<Icon name="arrow" className="ml-2" size={16} /></a></div>
      </div>
    </section>
    <MarketingFooter />
  </main>;
}
