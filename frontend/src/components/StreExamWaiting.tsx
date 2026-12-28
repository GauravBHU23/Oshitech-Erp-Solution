"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import { getStrePublicInfo } from "@/lib/strePublic";

type Candidate = { full_name: string; roll_no: string; registration_no: string; exam_title: string; photo_url: string | null; not_ready_reason: string | null };
type ExamInfo = { code: string; exam_date: string; exam_date_note?: string; exam_time: string; online_window_start?: string | null; online_window_end?: string | null };

const AUTO_CHECK_SECONDS = 60;

/** IST exam start from date + online window start (both set by the exam cell). */
export function examStartsAt(exam: ExamInfo | null): Date | null {
  if (!exam?.exam_date) return null;
  const time = (exam.online_window_start || "00:00:00").slice(0, 8).padEnd(8, ":00");
  const at = new Date(`${exam.exam_date}T${time}+05:30`);
  return Number.isNaN(at.getTime()) ? null : at;
}

function clock12(value?: string | null) {
  if (!value) return "";
  const [h, m] = value.split(":").map(Number);
  if (Number.isNaN(h)) return "";
  return `${((h + 11) % 12) + 1}:${String(m || 0).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

export default function StreExamWaiting({ candidate, rechecking, onRecheck }: { candidate: Candidate; rechecking: boolean; onRecheck: () => void | Promise<void> }) {
  const [exam, setExam] = useState<ExamInfo | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [nextCheck, setNextCheck] = useState(AUTO_CHECK_SECONDS);

  useEffect(() => {
    let alive = true;
    getStrePublicInfo().then((info) => { if (alive) setExam(info.exam); }).catch(() => undefined);
    return () => { alive = false; };
  }, []);

  // One timer drives the countdown and the automatic re-check every minute.
  const recheckRef = useRef(onRecheck);
  recheckRef.current = onRecheck;
  const resetRef = useRef<() => void>(() => undefined);
  const busyRef = useRef(rechecking);
  busyRef.current = rechecking;
  useEffect(() => {
    let remaining = AUTO_CHECK_SECONDS;
    const timer = window.setInterval(() => {
      setNow(Date.now());
      remaining -= 1;
      if (remaining <= 0) {
        remaining = AUTO_CHECK_SECONDS;
        if (!busyRef.current && document.visibilityState === "visible") void recheckRef.current();
      }
      setNextCheck(remaining);
    }, 1000);
    resetRef.current = () => { remaining = AUTO_CHECK_SECONDS; setNextCheck(remaining); };
    return () => window.clearInterval(timer);
  }, []);
  const startsAt = examStartsAt(exam);
  const left = startsAt ? Math.max(0, Math.floor((startsAt.getTime() - now) / 1000)) : 0;
  const parts = [["Days", Math.floor(left / 86400)], ["Hours", Math.floor(left / 3600) % 24], ["Minutes", Math.floor(left / 60) % 60], ["Seconds", left % 60]] as const;
  const dateText = startsAt ? startsAt.toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Kolkata" }) : "";
  const windowText = exam?.online_window_start && exam?.online_window_end ? `${clock12(exam.online_window_start)} – ${clock12(exam.online_window_end)}` : exam?.exam_time || "";

  return <section className="mx-auto max-w-3xl overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
    {/* Header */}
    <div className="relative isolate overflow-hidden bg-gradient-to-br from-indigo-50 via-white to-violet-50 px-6 py-8 sm:px-9">
      <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-16 -z-10 h-64 w-64 rounded-full bg-violet-200/50 blur-3xl" />
      <div className="flex items-start justify-between gap-5">
        <div className="min-w-0">
          <span className="inline-flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-[11px] font-semibold text-amber-800"><span className="h-2 w-2 animate-pulse rounded-full bg-amber-500" />Waiting for exam window</span>
          <p className="mt-4 text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">{candidate.exam_title}</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">Your exam isn&rsquo;t open yet</h1>
          <p className="mt-2 max-w-lg text-sm leading-6 text-slate-600">Keep this page open. It checks automatically, and when the window opens you go straight into the exam without signing in again.</p>
        </div>
        <span aria-hidden="true" className="hidden h-20 w-20 shrink-0 place-items-center rounded-3xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-200 sm:grid"><Icon name="clock" size={34} /></span>
      </div>
    </div>

    <div className="space-y-6 p-6 sm:p-9">
      {/* Countdown */}
      {startsAt && left > 0 && <div>
        <p className="text-xs font-semibold uppercase tracking-[.14em] text-slate-500">Exam starts in</p>
        <div className="mt-3 grid grid-cols-4 gap-2 sm:gap-3" role="timer" aria-live="off">
          {parts.map(([label, value]) => <div key={label} className="rounded-2xl border border-indigo-100 bg-indigo-50/60 px-2 py-3 text-center">
            <span className="block font-mono text-2xl font-bold tabular-nums text-indigo-700 sm:text-3xl">{String(value).padStart(2, "0")}</span>
            <span className="mt-1 block text-[10px] font-semibold uppercase tracking-wider text-slate-500 sm:text-[11px]">{label}</span>
          </div>)}
        </div>
      </div>}

      {/* Candidate + exam details */}
      <div className="grid gap-4 md:grid-cols-[1.1fr_1fr]">
        <div className="flex items-center gap-4 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
          {candidate.photo_url
            ? <img src={candidate.photo_url} alt="" className="h-16 w-16 shrink-0 rounded-2xl border-2 border-white object-cover shadow" />
            : <span className="grid h-16 w-16 shrink-0 place-items-center rounded-2xl bg-violet-100 text-violet-700"><Icon name="student" size={26} /></span>}
          <div className="min-w-0">
            <p className="truncate text-base font-semibold text-slate-900">{candidate.full_name}</p>
            <p className="mt-0.5 text-xs text-slate-500">Roll no. <b className="font-mono text-slate-700">{candidate.roll_no || candidate.registration_no}</b></p>
            {exam?.code && <span className="mt-2 inline-block rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-indigo-700 ring-1 ring-indigo-100">{exam.code}</span>}
          </div>
        </div>
        <dl className="grid grid-cols-1 gap-2 rounded-2xl border border-slate-200 p-4 text-sm">
          {dateText && <div className="flex items-center gap-2.5"><Icon name="calendar" size={15} className="shrink-0 text-indigo-600" /><dt className="sr-only">Date</dt><dd className="text-slate-700">{dateText}{exam?.exam_date_note ? <span className="ml-1.5 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700">{exam.exam_date_note}</span> : null}</dd></div>}
          {windowText && <div className="flex items-center gap-2.5"><Icon name="clock" size={15} className="shrink-0 text-indigo-600" /><dt className="sr-only">Time</dt><dd className="text-slate-700">{windowText} <span className="text-slate-400">(IST)</span></dd></div>}
          <div className="flex items-center gap-2.5"><Icon name="exam" size={15} className="shrink-0 text-indigo-600" /><dt className="sr-only">Mode</dt><dd className="text-slate-700">Online exam on this website</dd></div>
        </dl>
      </div>

      {/* Reason from the server */}
      {candidate.not_ready_reason && <div className="flex gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4">
        <Icon name="bell" size={18} className="mt-0.5 shrink-0 text-amber-600" />
        <p className="text-sm leading-6 text-amber-900">{candidate.not_ready_reason}</p>
      </div>}

      {/* Checklist */}
      <div>
        <p className="text-xs font-semibold uppercase tracking-[.14em] text-slate-500">Keep ready before the exam</p>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {[
            ["idcard", "A laptop or phone with full charge"],
            ["layers", "A stable internet connection"],
            ["home", "A quiet place where you will not be disturbed"],
            ["key", "This page open, or your registration number and date of birth to sign in"],
          ].map(([icon, text]) => <li key={text} className="flex items-start gap-2.5 rounded-xl bg-slate-50 px-3 py-2.5 text-sm text-slate-700"><Icon name={icon} size={15} className="mt-0.5 shrink-0 text-emerald-600" />{text}</li>)}
        </ul>
      </div>

      {/* Actions */}
      <div className="flex flex-col gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:items-center">
        <button onClick={() => { resetRef.current(); void onRecheck(); }} disabled={rechecking} className="btn-primary inline-flex items-center justify-center gap-2 !py-3 px-8 text-sm disabled:opacity-60">
          {rechecking ? <><Spinner />Checking…</> : <><Icon name="check" size={16} />Check now</>}
        </button>
        <Link href="/stre/candidate/login" className="btn-ghost inline-flex justify-center !py-3">Not you? Sign in again</Link>
        <p className="text-xs text-slate-500 sm:ml-auto">Next automatic check in <b className="tabular-nums text-slate-700">{nextCheck}s</b></p>
      </div>
    </div>
  </section>;
}
