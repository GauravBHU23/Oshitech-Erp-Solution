"use client";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { NGROK_SKIP_BROWSER_WARNING_HEADERS } from "@/lib/api";
import { formatDate } from "@/lib/stre";
import Icon from "@/components/Icon";
import StreShell from "@/components/StreShell";

type Verify = { valid: boolean; full_name?: string; roll_no?: string; exam_title?: string; exam_date?: string; award?: string; rank?: number | null; marks?: number | null; total_marks?: number } | null;

/** Certificate ke QR se: certificate asli hai ya nahi. */
export default function VerifyCertificatePage() {
  const { code } = useParams<{ code: string }>();
  const [v, setV] = useState<Verify>(null);
  useEffect(() => {
    fetch(`/api/v1/stre/certificate/verify/${encodeURIComponent(code)}/`, { headers: NGROK_SKIP_BROWSER_WARNING_HEADERS })
      .then((r) => r.json()).then(setV).catch(() => setV({ valid: false }));
  }, [code]);

  return (
    <StreShell support={false} notices={false}>
      <section className="light-hero relative isolate mb-5 overflow-hidden rounded-[28px] bg-[#0e172a] px-5 py-9 text-white sm:px-8 sm:py-11">
        <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-indigo-500/30 blur-3xl" />
        <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-fuchsia-400/15 blur-3xl" />
        <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-indigo-200">Student Talent Recognition Exam</p>
        <h1 className="relative mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Verify a certificate</h1>
        <p className="relative mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Scanned from a certificate's QR code — this confirms whether it was genuinely issued by the exam cell.</p>
      </section>
      <section className="mx-auto max-w-md overflow-hidden rounded-[28px] border border-slate-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
        {!v ? <p className="text-sm text-slate-500">Verifying…</p> : v.valid ? (
          <>
            <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-emerald-50 text-emerald-700"><Icon name="shield" size={30} /></div>
            <p className="mt-4 text-xs font-semibold uppercase tracking-[.16em] text-emerald-700">Genuine certificate</p>
            <h1 className="mt-2 text-2xl font-semibold text-slate-900">{v.full_name}</h1>
            <p className="mt-2 text-sm font-semibold text-slate-800">{v.award}{v.rank && v.award === "Certificate of Merit" ? ` · Rank ${v.rank}` : ""}</p>
            <p className="mt-1 text-sm text-slate-600">Roll no. <b className="font-mono">{v.roll_no}</b>{v.marks != null ? ` · ${v.marks}/${v.total_marks}` : ""}</p>
            <p className="mt-1 text-sm text-slate-600">{v.exam_title} · {formatDate(v.exam_date)}</p>
          </>
        ) : (
          <>
            <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-red-50 text-red-600"><Icon name="close" size={28} /></div>
            <h1 className="mt-4 text-2xl font-semibold text-slate-900">Not valid</h1>
            <p className="mt-2 text-sm text-slate-500">This certificate could not be verified. It may be fake or the result was withdrawn.</p>
          </>
        )}
      </section>
    </StreShell>
  );
}
