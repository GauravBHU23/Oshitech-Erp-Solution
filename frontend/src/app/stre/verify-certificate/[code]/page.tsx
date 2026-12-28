"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { NGROK_SKIP_BROWSER_WARNING_HEADERS } from "@/lib/api";
import { formatDate } from "@/lib/stre";
import Icon from "@/components/Icon";
import StreShell from "@/components/StreShell";

type Verify = { valid: boolean; full_name?: string; roll_no?: string; exam_title?: string; exam_date?: string; award?: string; rank?: number | null; marks?: number | null; total_marks?: number; percentage?: number | null; certificate_code?: string } | null;

/** Certificate verification result (opened by the QR code or the certificate number). */
export default function VerifyCertificatePage() {
  const { code } = useParams<{ code: string }>();
  const [v, setV] = useState<Verify>(null);
  useEffect(() => {
    fetch(`/api/v1/stre/certificate/verify/${encodeURIComponent(code)}/`, { headers: NGROK_SKIP_BROWSER_WARNING_HEADERS })
      .then((r) => r.json()).then(setV).catch(() => setV({ valid: false }));
  }, [code]);
  const topper = Boolean(v?.award?.includes("Topper"));
  const details: [string, string][] = v?.valid ? [
    ["Candidate", v.full_name ?? "-"],
    ["Award", v.award ?? "-"],
    ["Rank", v.rank ? `${v.rank}` : "-"],
    ["Marks", v.marks != null ? `${v.marks} / ${v.total_marks}${v.percentage != null ? ` (${v.percentage}%)` : ""}` : "-"],
    ["Roll number", v.roll_no ?? "-"],
    ["Certificate number", v.certificate_code ?? code.toUpperCase()],
    ["Exam", v.exam_title ?? "-"],
    ["Exam date", formatDate(v.exam_date)],
  ] : [];

  return (
    <StreShell support={false} notices={false} wide>
      {!v ? (
        <section className="grid min-h-[50vh] place-items-center rounded-[28px] border border-slate-200 bg-white"><p className="text-sm text-slate-500">Checking the certificate…</p></section>
      ) : v.valid ? (
        <section className="overflow-hidden rounded-[28px] border border-emerald-200 bg-white shadow-xl shadow-slate-200/60">
          <div className="relative isolate overflow-hidden bg-gradient-to-br from-emerald-600 to-teal-700 px-6 py-10 text-white sm:px-10">
            <div aria-hidden="true" className="pointer-events-none absolute -right-10 -top-16 h-64 w-64 rounded-full bg-white/10 blur-2xl" />
            <div className="relative flex flex-col items-start gap-5 sm:flex-row sm:items-center">
              <span className="grid h-20 w-20 shrink-0 place-items-center rounded-3xl bg-white/15 ring-1 ring-white/30"><Icon name="shield" size={40} /></span>
              <div>
                <p className="text-xs font-bold uppercase tracking-[.2em] text-emerald-100">Genuine certificate</p>
                <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{v.full_name}</h1>
                <p className="mt-2 text-sm text-emerald-50 sm:text-base">This certificate was issued by the STRE exam cell.</p>
              </div>
              {topper && <span className="rounded-full bg-amber-300 px-4 py-1.5 text-sm font-bold text-amber-950 sm:ml-auto">{v.award?.replace(" Certificate", "")}</span>}
            </div>
          </div>
          <dl className="grid gap-px bg-slate-100 sm:grid-cols-2 lg:grid-cols-4">
            {details.map(([label, value]) => (
              <div key={label} className="bg-white p-5">
                <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</dt>
                <dd className={`mt-1.5 break-words text-base font-semibold text-slate-900 ${label.includes("number") ? "font-mono" : ""}`}>{value}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-col gap-3 border-t border-slate-100 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
            <p className="text-xs leading-5 text-slate-500">Check that the name and certificate number above match the printed certificate.</p>
            <Link href="/stre/verify-certificate" className="btn-primary !py-2.5"><Icon name="qr" size={16} className="mr-2" />Verify another certificate</Link>
          </div>
        </section>
      ) : (
        <section className="overflow-hidden rounded-[28px] border border-red-200 bg-white shadow-xl shadow-slate-200/60">
          <div className="bg-gradient-to-br from-red-600 to-rose-700 px-6 py-10 text-white sm:px-10">
            <span className="grid h-20 w-20 place-items-center rounded-3xl bg-white/15 ring-1 ring-white/30"><Icon name="close" size={38} /></span>
            <p className="mt-5 text-xs font-bold uppercase tracking-[.2em] text-red-100">Not verified</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">No certificate found</h1>
            <p className="mt-2 max-w-2xl text-sm text-red-50 sm:text-base">There is no published STRE certificate with the number <b className="font-mono">{code.toUpperCase()}</b>.</p>
          </div>
          <div className="grid gap-4 p-6 sm:grid-cols-3 sm:p-8">
            {[["Check the number", "It has 10 letters and digits. Compare it again with the printed certificate."],
              ["Results may be hidden", "A certificate can be checked only while the exam's results are published."],
              ["Still not found?", "The certificate may not be genuine. Contact the STRE exam cell."]].map(([t, d]) => (
              <div key={t} className="rounded-2xl border border-slate-200 bg-slate-50/60 p-4"><p className="text-sm font-semibold text-slate-900">{t}</p><p className="mt-1 text-xs leading-5 text-slate-600">{d}</p></div>
            ))}
          </div>
          <div className="border-t border-slate-100 p-5 sm:p-6"><Link href="/stre/verify-certificate" className="btn-primary !py-2.5"><Icon name="qr" size={16} className="mr-2" />Try again</Link></div>
        </section>
      )}
    </StreShell>
  );
}
