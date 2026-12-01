import Link from "next/link";
import BookDemoForm from "@/components/BookDemoForm";
import Icon from "@/components/Icon";
import InteractiveProductDemo from "@/components/InteractiveProductDemo";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";

const registrations = [
  { title: "Student registration", description: "Apply to your school with its registration code.", href: "/register/student", icon: "student", tone: "bg-emerald-50 text-emerald-700" },
  { title: "Teacher registration", description: "Send your application to your school for review.", href: "/register/teacher", icon: "teacher", tone: "bg-sky-50 text-sky-700" },
];

export default function DemoPage() {
  return <main className="home-page min-h-screen overflow-hidden bg-white text-slate-900">
    <SiteHeader />
    <section className="relative isolate overflow-hidden bg-[#f4f7ff] px-4 pb-12 pt-10 sm:px-8 sm:pb-16 sm:pt-14">
      <div aria-hidden="true" className="absolute -left-28 -top-24 -z-10 h-80 w-80 rounded-full bg-indigo-300/35 blur-[100px]" />
      <div aria-hidden="true" className="absolute -right-24 top-24 -z-10 h-96 w-96 rounded-full bg-cyan-200/40 blur-[110px]" />
      <div className="mx-auto max-w-7xl">
        <div className="mx-auto max-w-3xl text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/75 px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-[.16em] text-indigo-700 shadow-sm"><span className="h-2 w-2 rounded-full bg-emerald-500" />Interactive product demo</span>
          <h1 className="mt-5 text-3xl font-semibold leading-tight tracking-[-.035em] text-slate-950 sm:text-5xl">Explore the school workspace, <span className="bg-gradient-to-r from-indigo-700 via-sky-700 to-cyan-700 bg-clip-text text-transparent">one step at a time.</span></h1>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base sm:leading-7">Choose a section in the sample dashboard to see how academics, student services, exams and results fit together. The demo uses sample information and needs no login.</p>
        </div>
        <div className="mt-8 sm:mt-10"><InteractiveProductDemo /></div>
        <p className="mt-5 text-center text-xs leading-5 text-slate-500">This is a visual product preview. School records and account information are not shown here.</p>
      </div>
    </section>

    <section className="px-4 py-10 sm:px-8 sm:py-14">
      <div className="mx-auto grid max-w-7xl gap-6 lg:grid-cols-[1.05fr_.95fr] lg:gap-8">
        <div id="book-demo" className="scroll-mt-24 rounded-[26px] border border-indigo-100 bg-gradient-to-br from-indigo-50 via-white to-cyan-50 p-5 sm:p-8">
          <div className="mb-5 max-w-lg"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Arrange a walkthrough</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Book a school demo</h2><p className="mt-2 text-sm leading-6 text-slate-600">Share your school details and a preferred time. Our team will contact you to arrange a walkthrough.</p></div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"><BookDemoForm /></div>
        </div>
        <aside id="registration" className="scroll-mt-24 rounded-[26px] border border-slate-200 bg-white p-5 shadow-sm sm:p-8">
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Registration</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Applying to a school?</h2><p className="mt-2 text-sm leading-6 text-slate-600">Choose the right application form. Your school reviews and approves student and teacher registrations.</p>
          <div className="mt-5 space-y-3">{registrations.map((item) => <Link key={item.href} href={item.href} className="group flex items-center gap-3 rounded-2xl border border-slate-200 p-4 transition hover:border-indigo-200 hover:bg-indigo-50/50"><span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${item.tone}`}><Icon name={item.icon} size={19} /></span><span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-slate-900">{item.title}</span><span className="mt-1 block text-xs leading-5 text-slate-500">{item.description}</span></span><Icon name="arrow" size={16} className="shrink-0 text-indigo-600 transition group-hover:translate-x-0.5" /></Link>)}</div>
        </aside>
      </div>
    </section>
    <MarketingFooter />
  </main>;
}
