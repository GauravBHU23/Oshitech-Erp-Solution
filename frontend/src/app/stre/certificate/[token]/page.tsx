"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { formatDate, streClassLabel } from "@/lib/stre";
import Icon from "@/components/Icon";
import type { StreResultData } from "@/components/StreResultCard";

// Gold, silver and bronze for ranks 1-3; indigo for participation.
const THEMES = {
  1: { ink: "#8a5a00", light: "#fff7e0", mid: "#e0ac2e", dark: "#9a6b06", label: "First Topper", ordinal: "1st" },
  2: { ink: "#475569", light: "#f4f6f9", mid: "#a8b3c2", dark: "#5b6676", label: "Second Topper", ordinal: "2nd" },
  3: { ink: "#7c3f16", light: "#fbefe6", mid: "#c9824f", dark: "#8a4a1f", label: "Third Topper", ordinal: "3rd" },
  0: { ink: "#3730a3", light: "#eef0ff", mid: "#8b93e8", dark: "#3f46b8", label: "Participation", ordinal: "" },
} as const;

function Medal({ t }: { t: (typeof THEMES)[1] }) {
  return (
    <svg viewBox="0 0 120 150" className="h-full w-full" aria-hidden="true">
      <path d="M38 78 22 146l22-12 12 16 14-62Z" fill={t.dark} />
      <path d="M82 78l16 68-22-12-12 16-14-62Z" fill={t.mid} />
      {Array.from({ length: 24 }).map((_, i) => (
        <path key={i} d="M60 6l5 12H55Z" fill={t.mid} transform={`rotate(${i * 15} 60 56)`} />
      ))}
      <circle cx="60" cy="56" r="42" fill={t.mid} />
      <circle cx="60" cy="56" r="35" fill={t.light} stroke={t.dark} strokeWidth="2" />
      <circle cx="60" cy="56" r="30" fill="none" stroke={t.mid} strokeWidth="1" strokeDasharray="2 3" />
      <text x="60" y="58" textAnchor="middle" fontFamily="Georgia, serif" fontWeight="700" fontSize="22" fill={t.ink}>{t.ordinal}</text>
      <text x="60" y="74" textAnchor="middle" fontFamily="Arial, sans-serif" fontWeight="700" fontSize="8" letterSpacing="1.5" fill={t.ink}>RANK</text>
    </svg>
  );
}

function Corner({ color, className }: { color: string; className: string }) {
  return (
    <svg viewBox="0 0 80 80" className={`absolute h-[9%] w-auto ${className}`} aria-hidden="true">
      <path d="M4 76V20Q4 4 20 4h56" fill="none" stroke={color} strokeWidth="3" />
      <path d="M14 76V26q0-12 12-12h50" fill="none" stroke={color} strokeWidth="1.2" />
      <circle cx="20" cy="20" r="4" fill={color} />
    </svg>
  );
}

/** Topper (rank 1-3) / participation certificate: A4 landscape, print / Save as PDF, QR to verify. */
export default function StreCertificatePage() {
  const { token } = useParams<{ token: string }>();
  const [r, setR] = useState<StreResultData | null>(null);
  const [error, setError] = useState("");
  const [origin, setOrigin] = useState("");

  useEffect(() => {
    setOrigin((process.env.NEXT_PUBLIC_APP_URL || window.location.origin).replace(/\/+$/, ""));
    api<StreResultData & { valid: boolean }>(`/stre/certificate/verify/${encodeURIComponent(token)}/`, { silent: true })
      .then((d) => (d.award ? setR(d) : setError("A certificate is given only to candidates who appeared in the exam.")))
      .catch((e) => setError(e instanceof ApiError ? e.message.replace(/^detail:\s*/, "") : "Could not load the certificate."));
  }, [token]);

  const topper = Boolean(r?.award?.includes("Topper"));
  const t = THEMES[(topper && r?.rank && r.rank <= 3 ? r.rank : 0) as 0 | 1 | 2 | 3];

  return (
    <main className="certificate-page stre-page min-h-screen bg-[#f6f7fb] px-3 py-4 sm:px-6 sm:py-8">
      <style>{`@media print { @page { size: A4 landscape; margin: 0; } .certificate-page { padding: 0 !important; background: #fff !important; } .cert-sheet { box-shadow: none !important; border-radius: 0 !important; width: 297mm !important; height: 210mm !important; max-width: none !important; min-width: 0 !important; } } .cert-sheet, .cert-sheet * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }`}</style>
      <div className="no-print mx-auto mb-4 flex max-w-[1100px] flex-wrap items-center justify-between gap-2">
        <Link href="/stre/result" className="btn-ghost !py-2.5"><Icon name="arrow" size={15} className="mr-2 rotate-180" />Back to result</Link>
        <button className="btn-primary !py-2.5" disabled={!r} onClick={() => window.print()}><Icon name="printer" size={16} className="mr-2" />Print / Save as PDF</button>
      </div>
      {error && <p role="alert" className="no-print mx-auto max-w-md rounded-2xl border border-amber-200 bg-amber-50 p-4 text-center text-sm text-amber-900 shadow-sm">{error}</p>}
      {!r && !error && <p className="text-center text-sm text-slate-500">Loading certificate…</p>}
      {r && (
        <div className="overflow-x-auto">
          <article className="cert-sheet mx-auto aspect-[297/210] w-full min-w-[760px] max-w-[1100px] overflow-hidden rounded-2xl bg-white shadow-2xl"
            style={{ backgroundImage: `radial-gradient(circle at 50% 45%, ${t.light} 0%, #fffdf8 55%, #fbf8f1 100%)` }}>
            <div className="relative h-full w-full p-[2.2%]">
              {/* frame */}
              <div className="absolute inset-[2.2%] rounded-sm" style={{ border: `5px solid ${t.mid}` }} />
              <div className="absolute inset-[3.4%] rounded-sm" style={{ border: `1.5px solid ${t.dark}` }} />
              <Corner color={t.dark} className="left-[3.4%] top-[3.4%]" />
              <Corner color={t.dark} className="right-[3.4%] top-[3.4%] -scale-x-100" />
              <Corner color={t.dark} className="bottom-[3.4%] left-[3.4%] -scale-y-100" />
              <Corner color={t.dark} className="bottom-[3.4%] right-[3.4%] -scale-100" />
              {/* watermark */}
              <img src="/logo-oshitech-256.png" alt="" aria-hidden="true" className="pointer-events-none absolute left-1/2 top-1/2 h-[46%] -translate-x-1/2 -translate-y-1/2 opacity-[0.045]" />

              <div className="relative flex h-full flex-col items-center justify-between px-[7%] pb-[4.5%] pt-[4.5%] text-center">
                <div className="flex w-full flex-col items-center">
                  <img src="/logo-oshitech-256.png" alt="Oshitech" className="h-[clamp(44px,6vw,66px)] w-auto rounded-full bg-white" />
                  <p className="mt-2 text-[clamp(8px,0.95vw,11px)] font-bold uppercase tracking-[.4em]" style={{ color: t.ink }}>Oshitech · Student Talent Recognition Exam</p>
                  <h1 className="mt-[1.2%] font-serif text-[clamp(28px,4.4vw,52px)] font-bold leading-none tracking-tight text-slate-900">
                    {topper ? "Certificate of Excellence" : "Certificate of Participation"}
                  </h1>
                  <div className="mt-[1.4%] flex items-center gap-3">
                    <span className="h-px w-[clamp(30px,6vw,80px)]" style={{ background: t.mid }} />
                    <span className="rounded-full px-4 py-1 text-[clamp(9px,1.05vw,12px)] font-bold uppercase tracking-[.25em] text-white" style={{ background: `linear-gradient(90deg, ${t.dark}, ${t.mid})` }}>
                      {topper ? `${t.label} · Rank ${r.rank}` : r.exam_title}
                    </span>
                    <span className="h-px w-[clamp(30px,6vw,80px)]" style={{ background: t.mid }} />
                  </div>
                </div>

                <div className="relative w-full">
                  {topper && <div className="absolute -top-[8%] right-[1%] h-[clamp(90px,13vw,150px)] w-[clamp(72px,10.5vw,120px)]"><Medal t={t as (typeof THEMES)[1]} /></div>}
                  <p className="font-serif text-[clamp(12px,1.35vw,16px)] italic text-slate-600">This is proudly presented to</p>
                  <p className="mx-auto mt-[1%] w-fit px-8 pb-1 font-serif text-[clamp(26px,3.8vw,46px)] font-semibold italic leading-tight text-slate-900" style={{ borderBottom: `2px solid ${t.mid}` }}>{r.full_name}</p>
                  <p className="mx-auto mt-[1.6%] max-w-[78%] text-[clamp(11px,1.2vw,14.5px)] leading-relaxed text-slate-700">
                    {r.father_name ? <>son / daughter of <b>{r.father_name}</b>, </> : null}
                    {r.class_level ? <>a student of {streClassLabel(r.class_level)}{r.school_name ? <> at <b>{r.school_name}</b></> : null}, </> : null}
                    {topper
                      ? <>for securing <b>Rank {r.rank}</b> with <b>{r.marks}/{r.total_marks}</b> marks ({r.percentage}%) in the {r.exam_title} held on {formatDate(r.exam_date)}, in recognition of outstanding performance.</>
                      : <>for participating in the {r.exam_title} held on {formatDate(r.exam_date)} and scoring <b>{r.marks}/{r.total_marks}</b> marks ({r.percentage}%).</>}
                  </p>
                </div>

                <div className="grid w-full grid-cols-3 items-end gap-4 text-[clamp(8.5px,0.95vw,11px)] text-slate-600">
                  <div className="space-y-0.5 text-left">
                    <p>Roll no. <b className="font-mono text-slate-900">{r.roll_no}</b></p>
                    <p>Certificate no. <b className="font-mono text-slate-900">{r.certificate_code}</b></p>
                    {r.published_at && <p>Issued on {formatDate(r.published_at)}</p>}
                    {origin && <p>Verify at {origin.replace(/^https?:\/\//, "")}/stre/verify-certificate</p>}
                  </div>
                  <div className="mx-auto flex flex-col items-center rounded-lg bg-white p-1.5 shadow-sm ring-1 ring-slate-200">
                    {origin && r.certificate_code && <QRCodeSVG value={`${origin}/stre/verify-certificate/${r.certificate_code}`} size={84} level="M" marginSize={1} title="Scan to verify" />}
                    <span className="mt-0.5 text-[8px] font-bold uppercase tracking-wider text-slate-700">Scan to verify</span>
                  </div>
                  <div className="text-right">
                    <div className="ml-auto flex h-14 w-44 items-end justify-center" style={{ borderBottom: `1.5px solid ${t.dark}` }}>
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src="/stre/controller-signature.png" alt="Signature of the Controller of Examination" width={140} height={60} className="mb-0.5 h-12 w-auto object-contain" />
                    </div>
                    <p className="mt-1 font-semibold text-slate-800">Controller of Examination</p>
                    <p>STRE Exam Cell, Oshitech</p>
                  </div>
                </div>
              </div>
            </div>
          </article>
        </div>
      )}
    </main>
  );
}
