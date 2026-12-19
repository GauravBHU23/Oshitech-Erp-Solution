import BookDemoForm from "@/components/BookDemoForm";
import InteractiveProductDemo from "@/components/InteractiveProductDemo";
import MarketingFooter from "@/components/MarketingFooter";
import SiteHeader from "@/components/SiteHeader";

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
      <div id="book-demo" className="scroll-mt-24 mx-auto max-w-3xl rounded-[26px] border border-indigo-100 bg-gradient-to-br from-indigo-50 via-white to-cyan-50 p-5 sm:p-8">
        <div className="mb-5 max-w-lg"><p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Arrange a walkthrough</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Book a school demo</h2><p className="mt-2 text-sm leading-6 text-slate-600">Share your school details and a preferred time. Our team will contact you to arrange a walkthrough.</p></div>
        <div className="public-info-card [--card-start:172] rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"><BookDemoForm /></div>
      </div>
    </section>
    <MarketingFooter />
  </main>;
}
