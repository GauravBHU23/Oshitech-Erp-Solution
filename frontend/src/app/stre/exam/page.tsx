"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreSystemCheck, { StreCameraMonitor, stopMedia } from "@/components/StreSystemCheck";
import StreShell from "@/components/StreShell";

interface CandidateProfile { full_name: string; roll_no: string; registration_no: string; exam_title: string; photo_url: string | null; signature_url: string | null; not_ready_reason: string | null }
interface ExamOption { id: string; text: string }
interface ExamQuestion { id: string; subject: string; section: string; section_key: string; text: string; marks: string | number; options: ExamOption[]; selected_option_id: string | null }
interface ExamState {
  status: "not_started" | "in_progress" | "submitted" | "auto_submitted";
  started_at: string | null;
  ends_at: string | null;
  remaining_seconds: number | null;
  active_section_key: string | null;
  active_section_label: string | null;
  section_remaining_seconds: number | null;
  section_number: number | null;
  section_count: number;
  section_time_limits?: Record<string, number>;
  questions: ExamQuestion[];
  score: string | number | null;
  total_marks?: number;
  correct_answers?: number;
  wrong_answers?: number;
  unanswered_answers?: number;
  accuracy?: number;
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
  const [instructionsAccepted, setInstructionsAccepted] = useState(false);
  const [exam, setExam] = useState<ExamState | null>(null);
  const [candidate, setCandidate] = useState<CandidateProfile | null>(null);
  const [wizardStep, setWizardStep] = useState<"confirm" | "pattern" | "instructions" | "check">("confirm");
  const [current, setCurrent] = useState(0);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [sectionRemaining, setSectionRemaining] = useState<number | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [issueText, setIssueText] = useState("");
  const [issueOpen, setIssueOpen] = useState(false);
  const [issueBusy, setIssueBusy] = useState(false);
  const [issueSent, setIssueSent] = useState(false);
  const timerRef = useRef<number | null>(null);
  const sectionRefreshPending = useRef(false);
  const [camera, setCamera] = useState<MediaStream | null>(null);
  const [rechecking, setRechecking] = useState(false);
  const finished = useRef(false);
  // Answers waiting to reach the server, newest choice per question. Saved one by one
  // (the server locks the session anyway), retried on network/server trouble, and
  // overlaid on every server state so a slow response never "un-ticks" a newer choice.
  const pendingAnswers = useRef(new Map<string, string>());
  const answerQueueRunning = useRef(false);
  const autoSubmitAt = useRef(0);
  const autoSubmitErrorShown = useRef(false);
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
    setInstructionsAccepted(hashParams.get("ack") === "1");
    if (!t) { setError("This exam link is missing a token. Open the exam lobby from your candidate exam portal."); setLoading(false); return; }
    setToken(t);
  }, []);

  const applyState = useCallback((data: ExamState) => {
    if (finished.current) return;
    if (data.status === "submitted" || data.status === "auto_submitted") {
      finished.current = true;
      pendingAnswers.current.clear();
    }
    const pending = pendingAnswers.current;
    setExam(pending.size ? { ...data, questions: data.questions.map((q) => (pending.has(q.id) ? { ...q, selected_option_id: pending.get(q.id)! } : q)) } : data);
    setRemaining(data.remaining_seconds);
    setSectionRemaining(data.section_remaining_seconds);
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

  const loadCandidate = useCallback(async (t: string) => {
    try {
      const data = await api<CandidateProfile>("/stre/exam/candidate/", { method: "POST", body: { token: t }, silent: true });
      setCandidate(data);
    } catch { /* keep the previous value — the state check already surfaces real errors */ }
  }, []);

  useEffect(() => { if (token) void loadState(token); }, [token, loadState]);
  useEffect(() => { if (token) void loadCandidate(token); }, [token, loadCandidate]);

  const recheckEligibility = async () => {
    if (!token || rechecking) return;
    setRechecking(true);
    try {
      await Promise.all([loadCandidate(token), loadState(token)]);
    } finally {
      setRechecking(false);
    }
  };
  useEffect(() => { setCurrent(0); }, [exam?.active_section_key]);

  useEffect(() => {
    if (!token || done) return;
    const ping = () => { void api("/stre/exam/ping/", { method: "POST", body: { token }, silent: true }).catch(() => {}); };
    ping();
    const interval = window.setInterval(ping, 20_000);
    return () => window.clearInterval(interval);
  }, [token, done]);

  const sendIssue = async () => {
    if (!token || issueBusy) return;
    setIssueBusy(true);
    try {
      await api("/stre/exam/report-issue/", { method: "POST", body: { token, note: issueText }, silent: true });
      setIssueSent(true); setIssueOpen(false); setIssueText("");
      toast.success("Your issue was sent to the exam cell.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not send your issue. Please try again.");
    } finally { setIssueBusy(false); }
  };

  const issuePanel = issueSent ? <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">The exam cell has received your issue and can contact you using your registration details.</p> : issueOpen ? (
    <form className="space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-3" onSubmit={(event) => { event.preventDefault(); void sendIssue(); }}>
      <label className="block text-xs font-semibold text-amber-950" htmlFor="exam-issue">Describe the problem for the exam cell</label>
      <textarea id="exam-issue" className="input min-h-20 bg-white" maxLength={500} required minLength={3} value={issueText} onChange={(event) => setIssueText(event.target.value)} placeholder="For example: answers are not saving or the exam page froze." />
      <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setIssueOpen(false)}>Cancel</button><button type="submit" className="btn-primary" disabled={issueBusy}>{issueBusy ? <Spinner /> : "Send to exam cell"}</button></div>
    </form>
  ) : null;

  const confirmCheck = async () => {
    const data = await api<ExamState>("/stre/exam/system-check/", { method: "POST", body: { token }, silent: true });
    setError("");
    applyState(data);
  };

  const start = async () => {
    if (starting || !instructionsAccepted || !camera || camera.getVideoTracks()[0]?.readyState !== "live") return;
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
      setSectionRemaining((prev) => (prev === null ? prev : Math.max(0, prev - 1)));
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
      if (!auto || !autoSubmitErrorShown.current) {
        toast.error(auto
          ? "Time is over. We are submitting your exam — please keep this page open. Your saved answers are safe."
          : err instanceof ApiError ? err.message : "Could not submit the exam. Check your connection and try again.");
      }
      if (auto) autoSubmitErrorShown.current = true;
    } finally {
      setSubmitting(false);
    }
  }, [token, submitting, applyState]);

  // Time's up on the client clock: ask the server to submit, retrying every 5 seconds
  // if the network or server is struggling (the server's own auto-submit sweep is the
  // real backstop if this call never gets through).
  useEffect(() => {
    if (exam?.status !== "in_progress" || remaining !== 0 || submitting) return;
    const wait = Math.max(0, autoSubmitAt.current + 5000 - Date.now());
    const timer = window.setTimeout(() => { autoSubmitAt.current = Date.now(); void submit(true); }, wait);
    return () => window.clearTimeout(timer);
  }, [exam?.status, remaining, submit, submitting]);

  useEffect(() => {
    if (exam?.status !== "in_progress" || sectionRemaining !== 0 || (remaining ?? 0) <= 0 || sectionRefreshPending.current) return;
    const refresh = () => {
      if (sectionRefreshPending.current) return;
      sectionRefreshPending.current = true;
      void loadState(token).finally(() => { sectionRefreshPending.current = false; });
    };
    refresh();
    const retry = window.setInterval(refresh, 3000);
    return () => window.clearInterval(retry);
  }, [exam?.status, sectionRemaining, remaining, token, loadState]);

  const finishSection = async () => {
    if (!token || !exam || submitting) return;
    if (!window.confirm("Finish this section now? Unanswered questions in it will stay blank, and the next section timer will start.")) return;
    setSubmitting(true);
    try {
      const data = await api<ExamState>("/stre/exam/advance-section/", { method: "POST", body: { token }, silent: true });
      applyState(data);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not move to the next section.");
      void loadState(token);
    } finally { setSubmitting(false); }
  };

  const flushAnswers = useCallback(async () => {
    if (answerQueueRunning.current || !token) return;
    answerQueueRunning.current = true;
    let failures = 0;
    try {
      while (pendingAnswers.current.size && !finished.current) {
        const [questionId, optionId] = pendingAnswers.current.entries().next().value as [string, string];
        setSaving(questionId);
        try {
          const data = await api<ExamState>("/stre/exam/answer/", { method: "POST", body: { token, question_id: questionId, selected_option_id: optionId }, silent: true });
          if (pendingAnswers.current.get(questionId) === optionId) pendingAnswers.current.delete(questionId);
          failures = 0;
          applyState(data);
        } catch (err) {
          // Network drop, timeout, overload (429) or a server hiccup: keep the answer and retry.
          const transient = !(err instanceof ApiError) || err.status === 0 || err.status === 429 || err.status >= 500;
          if (transient && failures < 6) {
            failures += 1;
            if (failures === 2) toast.error("The connection is slow. Your answer is being saved again automatically — please don't close this page.");
            await new Promise((resolve) => window.setTimeout(resolve, Math.min(15000, 1500 * 2 ** (failures - 1))));
            continue;
          }
          // The server refused it (e.g. time or section over) or it kept failing: show why and resync.
          pendingAnswers.current.clear();
          toast.error(err instanceof ApiError && !transient ? err.message : "We could not save your last answer. Check your internet connection, then select it again.");
          void loadState(token);
        }
      }
    } finally {
      answerQueueRunning.current = false;
      setSaving(null);
    }
  }, [token, applyState, loadState]);

  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (!pendingAnswers.current.size) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);

  const selectOption = (questionId: string, optionId: string) => {
    if (!exam || finished.current) return;
    pendingAnswers.current.set(questionId, optionId);
    setExam((prev) => prev ? { ...prev, questions: prev.questions.map((q) => (q.id === questionId ? { ...q, selected_option_id: optionId } : q)) } : prev);
    void flushAnswers();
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
          <Link href="/stre/candidate/login" className="btn-primary mt-4 inline-flex w-full sm:w-auto">Go to exam login</Link>
          <Link href="/" className="mt-3 block text-xs font-medium text-slate-400 hover:text-slate-600">Back to home page</Link>
        </div>
      </main>
    );
  }

  if ((!exam || exam.status === "not_started") && candidate?.not_ready_reason) {
    return (
      <StreShell notices={false}>
        <section className="mx-auto max-w-2xl overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
          <div className="light-hero relative isolate overflow-hidden bg-[#0e172a] px-6 py-8 text-white sm:px-8">
            <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-violet-500/30 blur-3xl" />
            <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-indigo-400/15 blur-3xl" />
            <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-violet-200">{candidate.exam_title}</p>
            <h1 className="relative mt-3 text-3xl font-semibold tracking-tight">Your exam isn&rsquo;t ready yet</h1>
            <p className="relative mt-3 max-w-lg text-sm leading-6 text-slate-300">This page checks your eligibility live. Once the exam window opens for you, press Check again and you will go straight in, without logging in again.</p>
          </div>
          <div className="space-y-5 p-6 sm:p-8">
            <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
              {candidate.photo_url
                ? <img src={candidate.photo_url} alt="" className="h-12 w-12 shrink-0 rounded-full border-2 border-white object-cover shadow-sm" />
                : <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-violet-100 text-violet-700"><Icon name="student" size={20} /></span>}
              <div>
                <p className="font-semibold text-slate-900">{candidate.full_name}</p>
                <p className="text-xs text-slate-500">Roll no. {candidate.roll_no || candidate.registration_no}</p>
              </div>
            </div>
            <div className="flex gap-3 rounded-2xl border border-violet-100 bg-violet-50/60 p-4">
              <Icon name="clock" size={18} className="mt-0.5 shrink-0 text-violet-600" />
              <p className="text-sm leading-6 text-slate-700">{candidate.not_ready_reason}</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <button onClick={recheckEligibility} disabled={rechecking} className="btn-primary inline-flex items-center justify-center gap-2 !py-3 px-8 text-sm disabled:opacity-60">
                {rechecking ? <><Spinner />Checking…</> : "Check again"}
              </button>
              <Link href="/stre/candidate/login" className="btn-ghost !py-3">Not you? Sign in again</Link>
            </div>
          </div>
        </section>
      </StreShell>
    );
  }

  if (!exam || exam.status === "not_started") {
    const negMark = Number(exam?.negative_marking ?? 0);
    const steps = [
      { key: "confirm", label: "Your details" },
      { key: "pattern", label: "Exam pattern" },
      { key: "instructions", label: "Instructions" },
      { key: "check", label: "Device check" },
    ] as const;
    const stepIndex = steps.findIndex((s) => s.key === wizardStep);

    return (
      <main className="min-h-dvh bg-[#f6f7fb] p-4 sm:p-6">
        <div className="mx-auto w-full max-w-2xl">
          <section className="light-hero relative isolate mb-5 overflow-hidden rounded-[28px] bg-[#0e172a] px-5 py-9 text-white sm:px-8 sm:py-11">
            <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-indigo-500/30 blur-3xl" />
            <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-fuchsia-400/15 blur-3xl" />
            <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-indigo-200">Online Exam</p>
            <h1 className="relative mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Ready to start?</h1>
            <p className="relative mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Once you click Start, your timer begins and cannot be paused.</p>
          </section>

          <section className="mb-5 flex items-center gap-2 overflow-hidden rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
            {steps.map((s, index) => (
              <div key={s.key} className="flex min-w-0 flex-1 items-center gap-2">
                <span className={`grid h-6 w-6 shrink-0 place-items-center rounded-full text-[10px] font-bold ${index < stepIndex ? "bg-emerald-600 text-white" : index === stepIndex ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-500"}`}>{index < stepIndex ? <Icon name="check" size={13} /> : index + 1}</span>
                <p className="truncate text-xs font-semibold text-slate-800">{s.label}</p>
                {index < steps.length - 1 && <span className="h-px min-w-2 flex-1 bg-slate-200" />}
              </div>
            ))}
          </section>

          <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
            <div className="space-y-5 p-5 sm:p-8">
              {wizardStep === "confirm" && (
                <>
                  <h2 className="text-lg font-semibold text-slate-900">Confirm your details</h2>
                  <p className="text-sm text-slate-600">Please check that these details are correct before you continue.</p>
                  <div className="flex flex-wrap items-start gap-5 rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
                    {candidate?.photo_url && <img src={candidate.photo_url} alt="Candidate photo" className="h-28 w-24 shrink-0 rounded-lg border border-slate-200 object-cover" />}
                    <dl className="grid flex-1 grid-cols-2 gap-x-4 gap-y-3 text-sm">
                      <div><dt className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Name</dt><dd className="mt-0.5 font-semibold text-slate-900">{candidate?.full_name || "—"}</dd></div>
                      <div><dt className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Roll number</dt><dd className="mt-0.5 font-semibold text-slate-900">{candidate?.roll_no || candidate?.registration_no || "—"}</dd></div>
                      <div className="col-span-2"><dt className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Exam</dt><dd className="mt-0.5 font-semibold text-slate-900">{candidate?.exam_title || "—"}</dd></div>
                    </dl>
                    {candidate?.signature_url && <div><img src={candidate.signature_url} alt="Candidate signature" className="h-12 w-32 rounded border border-slate-200 bg-white object-contain" /><p className="mt-1 text-center text-[10px] uppercase text-slate-500">Signature</p></div>}
                  </div>
                  <button type="button" onClick={() => setWizardStep("pattern")} disabled={!candidate} className="btn-primary w-full !py-3">{!candidate ? <Spinner /> : "Confirm & Next"}</button>
                </>
              )}

              {wizardStep === "pattern" && (
                <>
                  <h2 className="text-lg font-semibold text-slate-900">Exam pattern & marking scheme</h2>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
                      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-indigo-100 text-indigo-700"><Icon name="exam" size={17} /></span>
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Questions</p>
                        <p className="mt-0.5 text-sm font-semibold text-slate-900">{exam?.questions.length || "Shown at start"}</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
                      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-indigo-100 text-indigo-700"><Icon name="clock" size={17} /></span>
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Total duration</p>
                        <p className="mt-0.5 text-sm font-semibold text-slate-900">{exam?.total_marks ? `${exam.total_marks} marks` : "Shown at start"}</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
                      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-emerald-100 text-emerald-700"><Icon name="check" size={17} /></span>
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Positive marking</p>
                        <p className="mt-0.5 text-sm font-semibold text-emerald-800">Marks awarded per correct answer, shown with each question</p>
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
                  {exam?.section_time_limits && Object.entries(exam.section_time_limits).length > 0 && <div className="flex flex-wrap gap-2">{Object.entries(exam.section_time_limits).map(([label, minutes]) => <span key={label} className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-900">{label}: {minutes} min</span>)}</div>}
                  <button type="button" onClick={() => setWizardStep("instructions")} className="btn-primary w-full !py-3">Next</button>
                </>
              )}

              {wizardStep === "instructions" && (
                <>
                  <h2 className="text-lg font-semibold text-slate-900">General instructions & declaration</h2>
                  <p className="text-sm leading-6 text-slate-600">Make sure you have a stable internet connection. If you get disconnected, come back to this same link — your answers are saved and your timer keeps running. {exam?.section_time_limits && Object.keys(exam.section_time_limits).length > 0 ? "Each section has its own timer. When it ends, the exam moves to the next section and earlier sections close." : "The exam timer cannot be paused."}</p>
                  <ul className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 text-sm leading-6 text-slate-700">
                    <li>• Use this device for the whole exam. Do not switch devices after starting.</li>
                    <li>• Do not use Bluetooth, a second device, another person&rsquo;s help or other software during the exam.</li>
                    <li>• Keep the camera enabled for periodic snapshots during the exam.</li>
                    <li>• Your timer continues if you leave or lose connection. Return to this same link to resume.</li>
                  </ul>
                  <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-5 text-slate-700"><input type="checkbox" className="mt-1 h-4 w-4 shrink-0 accent-indigo-600" checked={instructionsAccepted} onChange={(event) => setInstructionsAccepted(event.target.checked)} /><span>I have read and understood all the instructions. I will take the exam by myself and will not use Bluetooth, unauthorized hardware or software, another device, or anyone&rsquo;s help.</span></label>
                  <button type="button" onClick={() => setWizardStep("check")} disabled={!instructionsAccepted} className="btn-primary w-full !py-3">Next</button>
                </>
              )}

              {wizardStep === "check" && (
                <>
                  <h2 className="text-lg font-semibold text-slate-900">Device check</h2>
                  <p className="text-sm text-slate-600">We check your camera, microphone and connection before the exam begins.</p>
                  {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
                  {camera ? (
                    <div role="status" className="rounded-2xl bg-emerald-50 p-4 text-sm text-emerald-800">
                      ✓ Camera, microphone and connection passed. Your microphone is off. Camera photos begin after you start.
                    </div>
                  ) : <StreSystemCheck confirm={confirmCheck} onReady={setCamera} />}
                  <button type="button" onClick={() => void start()} disabled={starting || !camera || !instructionsAccepted} className="btn-primary w-full !py-3">{starting ? <Spinner /> : "Start exam"}</button>
                </>
              )}

              <div className="space-y-2 border-t border-slate-100 pt-4">{issuePanel}{!issueOpen && !issueSent && <button type="button" className="text-sm font-semibold text-indigo-700 hover:text-indigo-900" onClick={() => setIssueOpen(true)}>Having a problem? Report it to the exam cell</button>}</div>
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
          <p className="mt-2 text-sm leading-6 text-slate-600">Your answers have been received and your exam attempt is closed.</p>
          <Link href="/stre/candidate/dashboard" className="btn-primary mt-5 inline-flex w-full justify-center sm:w-auto">Return to exam portal</Link>
          <Link href="/" className="mt-3 block text-xs font-medium text-slate-400 hover:text-slate-600">Back to home page</Link>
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
  const activeQuestions = exam.active_section_key ? questions.filter((item) => item.section_key === exam.active_section_key) : questions;
  const currentIndex = Math.min(current, Math.max(0, activeQuestions.length - 1));
  const q = activeQuestions[currentIndex];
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
          <button type="button" className="hidden rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-800 sm:block" onClick={() => setIssueOpen((open) => !open)}>Report a problem</button>
        </div>
        {exam.active_section_label && exam.section_remaining_seconds !== null && <div className="mx-auto mt-3 flex max-w-4xl items-center justify-between rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2 text-xs font-semibold text-indigo-900"><span>Section {exam.section_number} of {exam.section_count}: {exam.active_section_label}</span><span className="tabular-nums">Section time {formatClock(sectionRemaining ?? 0)}</span></div>}
      </header>

      <div className="mx-auto mt-5 grid max-w-4xl gap-5 px-4 sm:px-6 lg:grid-cols-[1fr_260px]">
        <section className="rounded-[28px] border border-slate-200 bg-white p-5 shadow-xl shadow-slate-200/70 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div><p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">{q.subject || "Shared questions"} · {q.section || "General"}</p><p className="mt-1 text-xs font-semibold uppercase tracking-wider text-slate-500">Question {currentIndex + 1} of {activeQuestions.length}</p></div>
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
            <button type="button" onClick={() => setCurrent((c) => Math.max(0, c - 1))} disabled={currentIndex === 0} className="btn-ghost">Previous</button>
            {currentIndex < activeQuestions.length - 1 ? (
              <button type="button" onClick={() => setCurrent((c) => Math.min(activeQuestions.length - 1, c + 1))} className="btn-primary">Next</button>
            ) : (
              exam.section_number && exam.section_count > exam.section_number ? <button type="button" onClick={() => void finishSection()} disabled={submitting || saving !== null} className="btn-primary">{submitting ? <Spinner /> : "Finish section and continue"}</button> : <button type="button" onClick={() => { if (window.confirm("Submit your exam now? You cannot change answers after submitting.")) void submit(false); }} disabled={submitting || saving !== null} className="btn-primary">{submitting ? <Spinner /> : "Submit exam"}</button>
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
              {activeQuestions.map((item, i) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setCurrent(i)}
                  className={`grid h-9 w-9 place-items-center rounded-lg text-xs font-semibold transition ${
                    i === currentIndex ? "bg-indigo-600 text-white" : item.selected_option_id ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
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
          <div className="space-y-2">{issuePanel}{!issueOpen && !issueSent && <button type="button" className="w-full rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2.5 text-sm font-semibold text-indigo-800" onClick={() => setIssueOpen(true)}>Report a problem to the exam cell</button>}</div>
        </aside>
      </div>
    </main>
  );
}
