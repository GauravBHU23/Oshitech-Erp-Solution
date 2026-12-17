"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";

interface ExamOption { id: string; text: string }
interface ExamQuestion { id: string; text: string; marks: string | number; options: ExamOption[]; selected_option_id: string | null }
interface ExamState {
  status: "not_started" | "in_progress" | "submitted" | "auto_submitted";
  started_at: string | null;
  ends_at: string | null;
  remaining_seconds: number | null;
  questions: ExamQuestion[];
  score: string | number | null;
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

  useEffect(() => {
    const hashParams = new URLSearchParams(window.location.hash.slice(1));
    const t = hashParams.get("token");
    if (!t) { setError("This exam link is missing a token. Open it from your status page's \"Start exam\" button."); setLoading(false); return; }
    setToken(t);
  }, []);

  const applyState = useCallback((data: ExamState) => {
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

  const start = async () => {
    setStarting(true);
    setError("");
    try {
      const data = await api<ExamState>("/stre/exam/start/", { method: "POST", body: { token } });
      applyState(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start the exam.");
    } finally {
      setStarting(false);
    }
  };

  // Server-authoritative countdown: tick locally every second, but remaining_seconds
  // is re-synced from the server on every answer-save response — never trust the
  // client clock as the source of truth for the deadline.
  const inProgress = exam?.status === "in_progress";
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
    return <main className="grid min-h-dvh place-items-center bg-slate-50"><p className="text-sm text-slate-500"><Spinner className="mr-2" />Loading your exam…</p></main>;
  }

  if (error && !exam) {
    return (
      <main className="grid min-h-dvh place-items-center bg-slate-50 p-6">
        <div className="max-w-md rounded-2xl border border-red-200 bg-white p-6 text-center shadow-sm">
          <p className="text-sm text-red-700">{error}</p>
          <Link href="/stre/status" className="btn-primary mt-4 inline-flex">Go to status page</Link>
        </div>
      </main>
    );
  }

  if (!exam || exam.status === "not_started") {
    return (
      <main className="grid min-h-dvh place-items-center bg-slate-50 p-6">
        <div className="max-w-md rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm sm:p-8">
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-600">Online Exam</p>
          <h1 className="mt-2 text-xl font-semibold text-slate-900">Ready to start?</h1>
          <p className="mt-3 text-sm leading-6 text-slate-600">Once you click Start, your timer begins and cannot be paused. Make sure you have a stable internet connection. If you get disconnected, come back to this same link — your answers are saved and your timer keeps running.</p>
          {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <button type="button" onClick={() => void start()} disabled={starting} className="btn-primary mt-5 w-full !py-3">{starting ? <Spinner /> : "Start exam"}</button>
        </div>
      </main>
    );
  }

  if (exam.status === "submitted" || exam.status === "auto_submitted") {
    return (
      <main className="grid min-h-dvh place-items-center bg-slate-50 p-6">
        <div className="max-w-md rounded-2xl border border-emerald-200 bg-white p-6 text-center shadow-sm sm:p-8">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-emerald-100 text-emerald-600"><Icon name="check" size={24} strokeWidth={2.2} /></span>
          <h1 className="mt-3 text-xl font-semibold text-slate-900">{exam.status === "auto_submitted" ? "Time was over — exam submitted" : "Exam submitted"}</h1>
          <p className="mt-2 text-sm text-slate-600">Your answers have been recorded. Your result will be available once the exam cell publishes it.</p>
          <Link href={`/stre/status#token=${encodeURIComponent(token)}`} className="btn-primary mt-5 inline-flex">Go to my status page</Link>
        </div>
      </main>
    );
  }

  const questions = exam.questions;
  const q = questions[current];
  const answeredCount = questions.filter((item) => item.selected_option_id).length;
  const low = remaining !== null && remaining <= 300;

  return (
    <main className="min-h-dvh bg-slate-50 pb-10">
      <header className={`sticky top-0 z-10 flex items-center justify-between gap-3 border-b px-4 py-3 sm:px-6 ${low ? "border-red-200 bg-red-50" : "border-slate-200 bg-white"}`}>
        <div>
          <p className="text-[11px] font-bold uppercase tracking-[.15em] text-indigo-600">Online Exam</p>
          <p className="text-xs text-slate-500">{answeredCount} of {questions.length} answered</p>
        </div>
        <div className={`flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold tabular-nums ${low ? "bg-red-600 text-white" : "bg-slate-900 text-white"}`}>
          <Icon name="clock" size={15} />
          {remaining !== null ? formatClock(remaining) : "--:--"}
        </div>
      </header>

      <div className="mx-auto mt-5 grid max-w-4xl gap-5 px-4 sm:px-6 lg:grid-cols-[1fr_200px]">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Question {current + 1} of {questions.length}</p>
            <p className="text-xs text-slate-500">{q.marks} mark{Number(q.marks) === 1 ? "" : "s"}</p>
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

        <aside className="rounded-2xl border border-slate-200 bg-white p-4 lg:sticky lg:top-20 lg:self-start">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Questions</p>
          <div className="mt-3 grid grid-cols-6 gap-2 lg:grid-cols-4">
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
          <button type="button" onClick={() => { if (window.confirm("Submit your exam now? You cannot change answers after submitting.")) void submit(false); }} disabled={submitting} className="btn-primary mt-4 w-full">{submitting ? <Spinner /> : "Submit exam"}</button>
        </aside>
      </div>
    </main>
  );
}
