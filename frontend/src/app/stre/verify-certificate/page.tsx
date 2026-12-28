"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import CertificateQrScanner from "@/components/CertificateQrScanner";
import HeroArtwork from "@/components/HeroArtwork";
import Icon from "@/components/Icon";
import StreShell from "@/components/StreShell";

/** Verify an STRE certificate by its number or by scanning its QR code. */
export default function VerifyCertificateLookupPage() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const open = (value: string) => router.push(`/stre/verify-certificate/${value}`);
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const clean = code.replace(/[^0-9a-z]/gi, "").toUpperCase();
    if (clean.length !== 10) { setError("Enter the 10-character certificate number printed on the certificate."); return; }
    open(clean);
  };
  return (
    <StreShell support={false} notices={false} wide>
      <section className="illustrated-hero relative isolate mb-5 overflow-hidden rounded-[28px] bg-[#0e172a] px-5 py-7 text-white sm:px-8 sm:py-8">
        <HeroArtwork file="15-stre-icon-results" />
        <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-violet-500/30 blur-3xl" />
        <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-indigo-400/15 blur-3xl" />
        <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-violet-200">Student Talent Recognition Exam</p>
        <h1 className="relative mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Verify a Certificate</h1>
        <p className="relative mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Enter the certificate number or scan the QR code printed on the certificate.</p>
      </section>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,0.82fr)_minmax(0,1.18fr)] lg:items-stretch">
        <aside aria-labelledby="stre-verify-intro-title" className="flex flex-col gap-5 rounded-[24px] border border-indigo-100 bg-gradient-to-br from-indigo-50 via-white to-violet-50 p-6 shadow-sm sm:p-7">
          <div>
            <h2 id="stre-verify-intro-title" className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">How to verify</h2>
            <ol className="mt-4 space-y-3">
              {[
                ["1", "Find the number or QR", "Both are printed at the bottom of every STRE certificate."],
                ["2", "Enter or scan it", "Type the 10-character number, or scan the QR with your camera."],
                ["3", "See the result", "It is checked against the exam cell's published results."],
              ].map(([n, title, text]) => (
                <li key={n} className="flex gap-3 rounded-2xl border border-indigo-100 bg-white p-3.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-indigo-600 text-sm font-bold text-white">{n}</span>
                  <span><span className="block text-sm font-semibold text-slate-900">{title}</span><span className="block text-xs leading-5 text-slate-500">{text}</span></span>
                </li>
              ))}
            </ol>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">A genuine certificate shows</h3>
            <ul className="mt-3 space-y-2.5 text-sm text-slate-700">
              <li className="flex items-start gap-2"><Icon name="student" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Candidate name &amp; roll number</li>
              <li className="flex items-start gap-2"><Icon name="award" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Award, rank &amp; marks</li>
              <li className="flex items-start gap-2"><Icon name="calendar" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Exam name &amp; date</li>
            </ul>
          </div>
        </aside>
        <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
          <div className="space-y-5 p-5 sm:p-8">
            <h2 className="text-lg font-semibold text-slate-900">Certificate check</h2>
            <form onSubmit={submit} noValidate className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5">
              <label className={`block text-xs font-semibold text-slate-800 ${error ? "has-error" : ""}`}>Certificate number<span className="text-red-500"> *</span>
                <input className="input mt-1.5 bg-white font-mono uppercase tracking-[.2em]" autoComplete="off" spellCheck={false} maxLength={14} placeholder="3F9A1C27B0" value={code} aria-invalid={error ? true : undefined} onChange={(e) => { setCode(e.target.value); setError(""); }} />
                {error ? <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{error}</span> : <span className="mt-1 block text-[11px] font-normal text-slate-500">Printed at the bottom left, after &ldquo;Certificate no.&rdquo;</span>}
              </label>
              <button className="btn-primary w-full !py-3 text-sm sm:w-auto sm:px-10"><Icon name="shield" size={15} className="mr-2" />Verify certificate</button>
            </form>
            <div className="flex items-center gap-3 text-[11px] font-bold uppercase tracking-[.16em] text-slate-400"><span className="h-px flex-1 bg-slate-200" />or scan the QR code<span className="h-px flex-1 bg-slate-200" /></div>
            <CertificateQrScanner onCode={open} />
          </div>
        </section>
      </div>
    </StreShell>
  );
}
