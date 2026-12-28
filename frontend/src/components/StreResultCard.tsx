"use client";
import Link from "next/link";
import { formatDate, streClassLabel } from "@/lib/stre";
import Icon from "@/components/Icon";
import type { StreReview } from "@/components/StreAnswerKey";

export type StreResultData = {
  roll_no: string; registration_no: string; full_name: string; exam_title: string; exam_date: string; total_marks: number;
  marks: number | null; is_absent: boolean; rank: number | null; percentage: number | null; award: string; candidates: number;
  correct_answers?: number | null; wrong_answers?: number | null; unanswered_answers?: number | null; accuracy?: number | null;
  father_name?: string; school_name?: string; class_level?: string; subject?: string; certificate_code?: string; published_at?: string;
  class_band?: string; review?: StreReview | null;
};

export default function ResultCard({ r }: { r: StreResultData }) {
  const merit = Boolean(r.award?.includes("Topper"));
  return (
    <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
      <div className="relative isolate overflow-hidden border-b border-indigo-100 bg-gradient-to-br from-indigo-50 via-violet-50 to-sky-50 px-5 py-6 sm:px-8 sm:py-7">
        <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-violet-200/50 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-[11px] font-bold uppercase tracking-[.18em] text-indigo-700">{r.exam_title} · Result</p>
            <h1 className="mt-2 text-2xl font-semibold text-slate-900 sm:text-3xl">{r.full_name}</h1>
            <p className="mt-1 text-sm text-slate-600">Roll no. {r.roll_no}{r.class_level ? ` · ${streClassLabel(r.class_level)}` : ""}{r.school_name ? ` · ${r.school_name}` : ""}</p>
          </div>
          {r.is_absent ? <span className="rounded-full bg-slate-200 px-3 py-1 text-xs font-semibold text-slate-700">Absent</span>
            : merit ? <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-800"><Icon name="award" size={14} />{r.award?.replace(" Certificate", "")}</span>
            : null}
        </div>
      </div>
      <div className="space-y-4 p-5 sm:p-8">
        {r.is_absent ? (
          <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-700">You were marked <b>absent</b> in this exam. Contact the exam cell if this is a mistake.</p>
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[["Rank", r.rank ? `#${r.rank}` : "—", `of ${r.candidates}${r.class_band ? ` in ${r.class_band}` : ""}`], ["Marks", r.marks ?? "—", `out of ${r.total_marks}`], ["Percentage", r.percentage != null ? `${r.percentage}%` : "—", ""], ["Exam date", formatDate(r.exam_date), ""]].map(([k, v, sub]) => (
              <div key={String(k)} className="rounded-xl border border-slate-200 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{k}</p>
                <p className="mt-1 text-xl font-bold text-slate-900">{v}</p>
                {sub && <p className="text-[11px] text-slate-500">{sub}</p>}
              </div>
            ))}
          </div>
        )}
        {!r.is_absent && r.correct_answers != null && <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[["Correct", r.correct_answers], ["Wrong", r.wrong_answers ?? 0], ["Unanswered", r.unanswered_answers ?? 0], ["Accuracy", r.accuracy != null ? `${r.accuracy}%` : "—"]].map(([label, value]) => <div key={String(label)} className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-3"><p className="text-[10px] font-semibold uppercase tracking-wide text-indigo-700">{label}</p><p className="mt-1 text-lg font-bold text-slate-900">{value}</p></div>)}
        </div>}
        {r.award && (
          <div className={`flex flex-col gap-3 rounded-2xl border p-4 sm:flex-row sm:items-center ${merit ? "border-amber-200 bg-amber-50" : "border-indigo-200 bg-indigo-50"}`}>
            <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl text-white ${merit ? "bg-amber-500" : "bg-indigo-600"}`}><Icon name="award" size={24} /></span>
            <div className="flex-1">
              <p className="font-semibold text-slate-900">{merit ? "Congratulations! " : ""}You have earned a {r.award}</p>
              <p className="text-xs text-slate-600">Download and print it. Anyone can check it is genuine by scanning its QR code.</p>
            </div>
            {r.certificate_code && <Link href={`/stre/certificate/${encodeURIComponent(r.certificate_code)}`} className="btn-primary w-full !py-3 sm:w-auto"><Icon name="download" size={15} className="mr-2" />Download certificate</Link>}
          </div>
        )}
      </div>
    </section>
  );
}

