"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreSystemCheck, { StreCameraMonitor, stopMedia } from "@/components/StreSystemCheck";

interface ExamOption { id: string; text: string }
interface ExamQuestion { id: string; text: string; marks: string | number; options: ExamOption[]; selected_option_id: string | null }
interface ExamState {
  status: "not_started" | "in_progress" | "submitted" | "auto_submitted";
  started_at: string | null;
  ends_at: string | null;
  remaining_seconds: number | null;
  questions: ExamQuestion[];
  score: string | number | null;
  negative_marking: string | number;
}

function formatClock(totalSeconds: number) {
  const h = Math.floor(totalSeconds / 3600);
  const m = Math.floor((totalSeconds % 3600) / 60);
  const s = totalSeconds % 60;
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`;
}

export default function StreExamPage() {
  const [token, setToken] = useState("");
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [exam, setExam] = useState<ExamState | null>(null);
  const [current, setCurrent] = useState(0);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const timerRef = useRef<number | null>(null);
  const [camera, setCamera] = useState<MediaStream | null>(null);
  const finished = useRef(false);
  const inProgress = exam?.status === "in_progress";
  const done = exam?.status === "submitted" || exam?.status === "auto_submitted";

  useEffect(() => {
    if (!camera) return;
    const track = camera.getVideoTracks()[0];
    const release = () => { stopMedia(camera); setCamera(null); };
    if (done || !track || track.readyState !== "live") { release(); return; }
    // A fresh check is required if the candidate waits ten minutes before starting.
    const expiry = !inProgress ? window.setTimeout(release, 10 * 60 * 1000) : undefined;
    track.addEventListener("ended", release);
    track.addEventListener("mute", release);
    window.addEventListener("pagehide", release);
    return () => {
      window.clearTimeout(expiry);
      track.removeEventListener("ended", release);
      track.removeEventListener("mute", release);
      window.removeEventListener("pagehide", release);
    };
  }, [camera, inProgress, done]);

  useEffect(() => () => stopMedia(camera), [camera]);

  useEffect(() => {
    const hashParams = new URLSearchParams(window.location.hash.slice(1));
    const t = hashParams.get("token");
    if (!t) { setError("This exam link is missing a token. Open it from your status page's \"Start exam\" button."); setLoading(false); return; }
    setToken(t);
  }, []);

  const applyState = useCallback((data: ExamState) => {
    if (finished.current) return;
    if (data.status === "submitted" || data.status === "auto_submitted") finished.current = true;
    setExam(data);
    setRemaining(data.remaining_seconds);
  }, []);

  const loadState = useCallback(async (t: string) => {
    try {
      const data = await api<ExamState>("/stre/exam/state/", { method: "POST", body: { token: t }, silent: true });
      applyState(data);
    } catch (err) {
      // Not started yet — that's expected on first visit, not an error to show.
      if (!(err instanceof ApiError && /not been started/i.test(err.message))) {
        setError(err instanceof ApiError ? err.message : "Could not load the exam.");
      }
    } finally {
      setLoading(false);
    }
  }, [applyState]);

  useEffect(() => { if (token) void loadState(token); }, [token, loadState]);

  const confirmCheck = async () => {
    const data = await api<ExamState>("/stre/exam/system-check/", { method: "POST", body: { token }, silent: true });
    setError("");
    applyState(data);
  };

  const start = async () => {
    if (starting || !camera || camera.getVideoTracks()[0]?.readyState !== "live") return;
    setStarting(true);
    setError("");
    try {
      const data = await api<ExamState>("/stre/exam/start/", { method: "POST", body: { token } });
      applyState(data);
    } catch (err) {
      setCamera(null);
      setError(err instanceof ApiError ? err.message : "Could not start the exam.");
    } finally {
      setStarting(false);
    }
  };

  // Server-authoritative countdown: tick locally every second, but remaining_seconds
  // is re-synced from the server on every answer-save response — never trust the
  // client clock as the source of truth for the deadline.
  useEffect(() => {
    if (!inProgress) return;
    if (timerRef.current) window.clearInterval(timerRef.current);
    timerRef.current = window.setInterval(() => {
      setRemaining((prev) => (prev === null ? prev : Math.max(0, prev - 1)));
    }, 1000);
    return () => { if (timerRef.current) window.clearInterval(timerRef.current); };
  }, [inProgress]);

  const submit = useCallback(async (auto = false) => {
    if (!token || submitting) return;
    setSubmitting(true);
    try {
      const data = await api<ExamState>("/stre/exam/submit/", { method: "POST", body: { token }, silent: true });
      applyState(data);
      if (auto) toast.error("Time is over — your exam was submitted automatically.");
      else toast.success("Exam submitted.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not submit the exam.");
    } finally {
      setSubmitting(false);
    }
  }, [token, submitting, applyState]);

  // Time's up on the client clock: ask the server to submit (the server's own
  // auto-submit sweep is the real backstop if this call never fires).
  useEffect(() => {
    if (exam?.status === "in_progress" && remaining === 0) void submit(true);
  }, [exam?.status, remaining, submit]);

  const selectOption = async (questionId: string, optionId: string) => {
    if (!exam || saving) return;
    setExam((prev) => prev ? { ...prev, questions: prev.questions.map((q) => (q.id === questionId ? { ...q, selected_option_id: optionId } : q)) } : prev);
    setSaving(questionId);
    try {
      const data = await api<ExamState>("/stre/exam/answer/", { method: "POST", body: { token, question_id: questionId, selected_option_id: optionId }, silent: true });
      applyState(data);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not save your answer. Check your connection and try again.");
      void loadState(token);
    } finally {
      setSaving(null);
    }
  };

  if (loading) {
    return <main className="grid min-h-dvh place-items-center bg-[#f6f7fb] px-4"><p className="text-sm text-slate-500"><Spinner className="mr-2" />Loading your exam…</p></main>;
  }

  if (error && !exam && !camera) {
    return (
      <main className="grid min-h-dvh place-items-center bg-[#f6f7fb] p-4 sm:p-6">
        <div className="w-full max-w-md overflow-hidden rounded-[28px] border border-red-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-red-100 text-red-600"><Icon name="close" size={22} strokeWidth={2.2} /></span>
          <p className="mt-4 text-sm text-red-700">{error}</p>
          <Link href="/stre/status" className="btn-primary mt-4 inline-flex w-full sm:w-auto">Go to status page</Link>
        </div>
      </main>
    );
  }

  if (!exam || exam.status === "not_started") {
    const negMark = Number(exam?.negative_marking ?? 0);
    return (
      <main className="min-h-dvh bg-[#f6f7fb] p-4 sm:p-6">
        <div className="mx-auto w-full max-w-2xl">
          <section className="relative isolate mb-5 overflow-hidden rounded-[28px] bg-[#0e172a] px-5 py-9 text-white sm:px-8 sm:py-11">
            <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-indigo-500/30 blur-3xl" />
            <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-fuchsia-400/15 blur-3xl" />
            <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-indigo-200">Online Exam</p>
            <h1 className="relative mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Ready to start?</h1>
            <p className="relative mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Once you click Start, your timer begins and cannot be paused.</p>
          </section>

          <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
            <div className="space-y-5 p-5 sm:p-8">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-indigo-100 text-indigo-700"><Icon name="exam" size={17} /></span>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Questions</p>
                    <p className="mt-0.5 text-sm font-semibold text-slate-900">{exam?.questions.length || "Shown at start"}</p>
                  </div>
                </div>
                <div className={`flex items-start gap-3 rounded-2xl border p-4 ${negMark > 0 ? "border-amber-200 bg-amber-50" : "border-slate-200 bg-slate-50/60"}`}>
                  <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${negMark > 0 ? "bg-amber-100 text-amber-700" : "bg-indigo-100 text-indigo-700"}`}><Icon name="shield" size={17} /></span>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Negative marking</p>
                    <p className={`mt-0.5 text-sm font-semibold ${negMark > 0 ? "text-amber-800" : "text-slate-900"}`}>{!exam ? "Shown after check" : negMark > 0 ? `−${negMark} per wrong answer` : "None — no marks deducted"}</p>
                  </div>
                </div>
              </div>
              <p className="text-sm leading-6 text-slate-600">Make sure you have a stable internet connection. If you get disconnected, come back to this same link — your answers are saved and your timer keeps running.</p>
              {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
              {camera ? (
                <div role="status" className="rounded-2xl bg-emerald-50 p-4 text-sm text-emerald-800">
                  ✓ Camera, microphone and connection passed. Your microphone is off. Camera photos begin after you start.
                </div>
              ) : <StreSystemCheck confirm={confirmCheck} onReady={setCamera} />}
              <button type="button" onClick={() => void start()} disabled={starting || !camera} className="btn-primary w-full !py-3">{starting ? <Spinner /> : "Start exam"}</button>
            </div>
          </section>
        </div>
      </main>
    );
  }

  if (exam.status === "submitted" || exam.status === "auto_submitted") {
    return (
      <main className="grid min-h-dvh place-items-center bg-[#f6f7fb] p-4 sm:p-6">
        <div className="w-full max-w-md overflow-hidden rounded-[28px] border border-emerald-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-emerald-100 text-emerald-600"><Icon name="check" size={26} strokeWidth={2.2} /></span>
          <h1 className="mt-4 text-xl font-semibold text-slate-900">{exam.status === "auto_submitted" ? "Time was over — exam submitted" : "Exam submitted"}</h1>
          <p className="mt-2 text-sm leading-6 text-slate-600">Your answers have been recorded. Your result will be available once the exam cell publishes it.</p>
          <div className="mt-5 flex flex-col gap-2 sm:flex-row sm:justify-center">
            <Link href={`/stre/feedback#token=${encodeURIComponent(token)}`} className="btn-primary inline-flex w-full sm:w-auto">Give feedback</Link>
            <Link href={`/stre/status#token=${encodeURIComponent(token)}`} className="btn-ghost inline-flex w-full sm:w-auto">Go to my status page</Link>
          </div>
        </div>
      </main>
    );
  }

  if (!camera) {
    return (
      <main className="min-h-dvh bg-[#f6f7fb] p-4">
        <div className="mx-auto max-w-xl space-y-4">
          <p className="text-right font-semibold tabular-nums">Time remaining {formatClock(remaining ?? 0)}</p>
          <StreSystemCheck resume onReady={setCamera} />
        </div>
      </main>
    );
  }

  const questions = exam.questions;
  const q = questions[current];
  const answeredCount = questions.filter((item) => item.selected_option_id).length;
  const low = remaining !== null && remaining <= 300;
  const negMark = Number(exam.negative_marking ?? 0);

  return (
    <main className="min-h-dvh bg-[#f6f7fb] pb-10">
      <StreCameraMonitor camera={camera} token={token} />
      <header className={`sticky top-0 z-10 border-b px-4 py-3 shadow-sm sm:px-6 ${low ? "border-red-200 bg-red-50" : "border-slate-200 bg-white"}`}>
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-3">
          <div>
            <p className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <span className="h-2 w-2 shrink-0 rounded-full bg-red-600 motion-safe:animate-pulse" />
              Camera monitoring is active
            </p>
            <p className="text-xs text-slate-500">{answeredCount} of {questions.length} answered{negMark > 0 ? ` · −${negMark} for each wrong answer` : ""}</p>
          </div>
          <div className={`flex shrink-0 items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold tabular-nums ${low ? "bg-red-600 text-white" : "bg-slate-900 text-white"}`}>
            <Icon name="clock" size={15} />
            {remaining !== null ? formatClock(remaining) : "--:--"}
          </div>
        </div>
      </header>

      <div className="mx-auto mt-5 grid max-w-4xl gap-5 px-4 sm:px-6 lg:grid-cols-[1fr_260px]">
        <section className="rounded-[28px] border border-slate-200 bg-white p-5 shadow-xl shadow-slate-200/70 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Question {current + 1} of {questions.length}</p>
            <div className="flex items-center gap-2 text-xs">
              <span className="rounded-full bg-emerald-100 px-2.5 py-1 font-semibold text-emerald-800">+{q.marks} if correct</span>
              {negMark > 0 && <span className="rounded-full bg-amber-100 px-2.5 py-1 font-semibold text-amber-800">−{negMark} if wrong</span>}
            </div>
          </div>
          <p className="mt-3 text-base font-medium leading-6 text-slate-900">{q.text}</p>
          <div className="mt-4 space-y-2">
            {q.options.map((opt) => (
              <label key={opt.id} className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3 text-sm transition ${q.selected_option_id === opt.id ? "border-indigo-500 bg-indigo-50" : "border-slate-200 hover:border-indigo-200"}`}>
                <input type="radio" name={`q-${q.id}`} checked={q.selected_option_id === opt.id} onChange={() => void selectOption(q.id, opt.id)} className="h-4 w-4 accent-indigo-600" />
                <span className="text-slate-800">{opt.text}</span>
                {saving === q.id && q.selected_option_id === opt.id && <Spinner className="ml-auto" />}
              </label>
            ))}
          </div>
          <div className="mt-6 flex items-center justify-between gap-3">
            <button type="button" onClick={() => setCurrent((c) => Math.max(0, c - 1))} disabled={current === 0} className="btn-ghost">Previous</button>
            {current < questions.length - 1 ? (
              <button type="button" onClick={() => setCurrent((c) => Math.min(questions.length - 1, c + 1))} className="btn-primary">Next</button>
            ) : (
              <button type="button" onClick={() => { if (window.confirm("Submit your exam now? You cannot change answers after submitting.")) void submit(false); }} disabled={submitting} className="btn-primary">{submitting ? <Spinner /> : "Submit exam"}</button>
            )}
          </div>
        </section>

        <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
          <div className="rounded-[28px] border border-slate-200 bg-white p-4 shadow-xl shadow-slate-200/70">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Questions</p>
              <span className="text-xs font-semibold text-slate-400">{answeredCount}/{questions.length} done</span>
            </div>
            <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${questions.length ? (answeredCount / questions.length) * 100 : 0}%` }} />
            </div>
            <div className="mt-4 grid grid-cols-6 gap-2 lg:grid-cols-5">
              {questions.map((item, i) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setCurrent(i)}
                  className={`grid h-9 w-9 place-items-center rounded-lg text-xs font-semibold transition ${
                    i === current ? "bg-indigo-600 text-white" : item.selected_option_id ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {i + 1}
                </button>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
              <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-indigo-600" />Current</span>
              <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-emerald-100" />Answered</span>
              <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-slate-100" />Not answered</span>
            </div>
            <button type="button" onClick={() => { if (window.confirm("Submit your exam now? You cannot change answers after submitting.")) void submit(false); }} disabled={submitting} className="btn-primary mt-4 w-full">{submitting ? <Spinner /> : "Submit exam"}</button>
          </div>
          {negMark > 0 && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs leading-5 text-amber-900">
              <Icon name="shield" size={15} className="mt-0.5 shrink-0 text-amber-700" />
              <p>Negative marking is on: <b>−{negMark} mark</b> for every wrong answer. Unanswered questions have no penalty.</p>
            </div>
          )}
        </aside>
      </div>
    </main>
  );
}
