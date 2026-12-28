"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreSystemCheck, { StreCameraMonitor, stopMedia } from "@/components/StreSystemCheck";
import StreShell from "@/components/StreShell";
import StreExamWaiting from "@/components/StreExamWaiting";
import StreExamFeedback from "@/components/StreExamFeedback";
import StreProctorCam, { loadFaceDetector, NO_FACE_MS, type FaceStatus, type WarningKind } from "@/components/StreProctorCam";

interface CandidateProfile { full_name: string; roll_no: string; registration_no: string; exam_title: string; photo_url: string | null; signature_url: string | null; not_ready_reason: string | null; pattern?: ExamPattern | null }
interface ExamPattern { question_count: number; total_marks: string; negative_marking: string; duration_minutes: number | null; sections: { label: string; questions: number; marks: string; minutes: number | null }[] }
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
  warning_count?: number;
  max_warnings?: number;
  auto_submit_reason?: string;
}

function formatClock(totalSeconds: number) {
  const h = Math.floor(totalSeconds / 3600);
  const m = Math.floor((totalSeconds % 3600) / 60);
  const s = totalSeconds % 60;
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`;
}

/** Circular countdown: the ring and the inner pie empty with the remaining time; amber under 10 min, red under 5 min. */
function TimerRing({ remaining, total, label }: { remaining: number | null; total: number; label: string }) {
  const left = Math.max(0, remaining ?? 0);
  const share = total > 0 ? Math.min(1, left / total) : 1;
  const tone = left <= 300 ? "text-red-600" : left <= 600 ? "text-amber-500" : "text-indigo-600";
  const r = 22;
  const c = 2 * Math.PI * r;
  return (
    <div className="flex items-center gap-3" role="timer" aria-label={`${label}: ${formatClock(left)}`}>
      <span className={`relative h-12 w-12 shrink-0 ${tone}`} aria-hidden="true">
        {/* Inner fill: a pie that empties with the remaining time. */}
        <span className="absolute inset-[6px] rounded-full opacity-30" style={{ background: `conic-gradient(currentColor ${share * 360}deg, transparent 0deg)` }} />
        <svg viewBox="0 0 52 52" className="absolute inset-0 h-12 w-12 -rotate-90">
          <circle cx="26" cy="26" r={r} fill="none" stroke="currentColor" strokeOpacity=".15" strokeWidth="5" />
          <circle cx="26" cy="26" r={r} fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - share)} className="transition-[stroke-dashoffset] duration-1000 ease-linear" />
        </svg>
      </span>
      <div className="leading-tight">
        <p className="text-[10px] font-bold uppercase tracking-[.14em] text-slate-500">{label}</p>
        <p className={`font-mono text-2xl font-bold tabular-nums ${left <= 300 ? "text-red-600" : "text-slate-900"}`}>{remaining !== null ? formatClock(left) : "--:--"}</p>
      </div>
    </div>
  );
}

/** Live connection to the exam server: round-trip time every 20 s, plus the browser's speed estimate. */
function ConnectionStatus() {
  const [online, setOnline] = useState(true);
  const [ms, setMs] = useState<number | null>(null);
  const [mbps, setMbps] = useState<number | null>(null);
  useEffect(() => {
    let alive = true;
    const conn = (navigator as Navigator & { connection?: { downlink?: number; addEventListener?: (t: string, f: () => void) => void; removeEventListener?: (t: string, f: () => void) => void } }).connection;
    const readSpeed = () => setMbps(typeof conn?.downlink === "number" ? conn.downlink : null);
    const ping = async () => {
      if (!navigator.onLine) { setOnline(false); return; }
      const start = performance.now();
      try {
        const r = await fetch("/api/health/", { cache: "no-store" });
        if (!alive) return;
        setOnline(r.ok);
        setMs(Math.round(performance.now() - start));
      } catch { if (alive) setOnline(false); }
      readSpeed();
    };
    const up = () => { setOnline(true); void ping(); };
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    conn?.addEventListener?.("change", readSpeed);
    void ping();
    const t = window.setInterval(() => void ping(), 20_000);
    return () => { alive = false; window.clearInterval(t); window.removeEventListener("online", up); window.removeEventListener("offline", down); conn?.removeEventListener?.("change", readSpeed); };
  }, []);
  const tone = !online ? "red" : ms !== null && ms > 800 ? "amber" : "green";
  const label = !online ? "Offline" : ms === null ? "Checking…" : ms > 800 ? "Slow" : "Good";
  const dot = tone === "red" ? "bg-red-500" : tone === "amber" ? "bg-amber-500" : "bg-emerald-500";
  return (
    <div className="leading-tight" role="status" aria-label={`Internet connection: ${label}`}>
      <p className="text-[10px] font-bold uppercase tracking-[.14em] text-slate-500">Internet</p>
      <p className={`mt-0.5 flex items-center gap-1.5 text-sm font-bold ${tone === "red" ? "text-red-600" : tone === "amber" ? "text-amber-600" : "text-emerald-700"}`}><span className={`h-2.5 w-2.5 rounded-full ${dot} ${online ? "" : "motion-safe:animate-pulse"}`} />{label}</p>
      <p className="font-mono text-[11px] text-slate-500">{online && ms !== null ? `${ms} ms` : "—"}{online && mbps !== null ? ` · ~${mbps} Mbps` : ""}</p>
    </div>
  );
}

interface SectionGroup { key: string; label: string; questions: ExamQuestion[] }

/** Questions grouped by section, in the order the exam serves them. */
function groupBySection(questions: ExamQuestion[]): SectionGroup[] {
  const groups: SectionGroup[] = [];
  for (const item of questions) {
    const key = item.section_key || "general";
    let group = groups.find((g) => g.key === key);
    if (!group) { group = { key, label: item.section || "General", questions: [] }; groups.push(group); }
    group.questions.push(item);
  }
  return groups;
}

const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H"];

function enterFullscreen() {
  if (typeof document === "undefined" || !document.fullscreenEnabled || document.fullscreenElement) return;
  void document.documentElement.requestFullscreen?.({ navigationUI: "hide" }).catch(() => {});
}

export default function StreExamPage() {
  const [token, setToken] = useState("");
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [instructionsAccepted, setInstructionsAccepted] = useState(false);
  const [feedbackDone, setFeedbackDone] = useState(false);
  const markFeedbackDone = useCallback(() => setFeedbackDone(true), []);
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

  // Full screen is required while the exam runs. Browsers always let Esc leave full
  // screen, so when that happens the questions are hidden behind a lock screen until
  // the candidate returns. (iPhone Safari has no page full screen — nothing to enforce.)
  const [fullscreen, setFullscreen] = useState(true);
  useEffect(() => {
    if (!inProgress || !document.fullscreenEnabled) { setFullscreen(true); return; }
    const sync = () => {
      setFullscreen(Boolean(document.fullscreenElement));
      if (!document.fullscreenElement) reportWarning.current("fullscreen_exit");
    };
    setFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, [inProgress]);

  // Leaving the exam window is a warning. The server counts warnings (so a reload does
  // not reset them) and submits the exam itself after the last allowed one.
  const [faceStatus, setFaceStatus] = useState<FaceStatus>("loading");
  const [warning, setWarning] = useState<{ message: string; count: number; max: number } | null>(null);
  const reportWarning = useRef<(kind: WarningKind) => void>(() => {});
  const quietUntil = useRef(0);
  const [confirmFinish, setConfirmFinish] = useState(false);
  useEffect(() => { quietUntil.current = Date.now() + 4000; }, [exam?.active_section_key]);
  useEffect(() => {
    if (!inProgress) return;
    const left = () => reportWarning.current("tab_switch");
    const hidden = () => { if (document.hidden) left(); };
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("blur", left);
    return () => {
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("blur", left);
    };
  }, [inProgress]);
  useEffect(() => {
    if (done && document.fullscreenElement) void document.exitFullscreen?.().catch(() => {});
  }, [done]);

  useEffect(() => {
    const hashParams = new URLSearchParams(window.location.hash.slice(1));
    const t = hashParams.get("token");
    // The candidate must tick the declaration themselves; it is never pre-ticked.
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

  // The face model is ~14 MB; start downloading it during the system check, not at the start.
  useEffect(() => { if (wizardStep === "check" || inProgress) void loadFaceDetector().catch(() => {}); }, [wizardStep, inProgress]);

  reportWarning.current = (kind: WarningKind) => {
    if (!token || finished.current) return;
    // Moving to the next section is part of the exam, not suspicious: no warnings for a moment around it.
    if (Date.now() < quietUntil.current) return;
    void api<ExamState & { counted: boolean; message: string }>("/stre/exam/warning/", { method: "POST", body: { token, kind }, silent: true })
      .then((data) => {
        if (data.counted && data.status === "in_progress") setWarning({ message: data.message, count: data.warning_count ?? 0, max: data.max_warnings ?? 5 });
        applyState(data);
      })
      .catch(() => {});
  };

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

  // "Mark for review" and "visited" are the candidate's own notes, kept on this device only; they do not change marks.
  const [marked, setMarked] = useState<string[]>([]);
  const [visited, setVisited] = useState<string[]>([]);
  const storeKey = exam?.started_at ? `stre-exam-palette:${exam.started_at}` : "";
  useEffect(() => {
    if (!storeKey) return;
    try {
      const saved = JSON.parse(window.localStorage.getItem(storeKey) || "{}") as { marked?: string[]; visited?: string[] };
      setMarked(saved.marked ?? []);
      setVisited(saved.visited ?? []);
    } catch { /* ignore a broken entry */ }
  }, [storeKey]);
  useEffect(() => {
    if (!storeKey) return;
    try { window.localStorage.setItem(storeKey, JSON.stringify({ marked, visited })); } catch { /* storage full or blocked */ }
  }, [storeKey, marked, visited]);
  const currentQuestionId = (() => {
    if (!exam || exam.status !== "in_progress") return "";
    const list = exam.active_section_key ? exam.questions.filter((item) => item.section_key === exam.active_section_key) : exam.questions;
    return list[Math.min(current, Math.max(0, list.length - 1))]?.id ?? "";
  })();
  useEffect(() => {
    if (currentQuestionId) setVisited((v) => (v.includes(currentQuestionId) ? v : [...v, currentQuestionId]));
  }, [currentQuestionId]);
  const toggleMarked = (id: string) => setMarked((m) => (m.includes(id) ? m.filter((x) => x !== id) : [...m, id]));

  useEffect(() => {
    if (!token || done) return;
    const ping = () => { void api("/stre/exam/ping/", { method: "POST", body: { token }, silent: true }).catch(() => {}); };
    ping();
    const interval = window.setInterval(ping, 20_000);
    return () => window.clearInterval(interval);
  }, [token, done]);

  // Keep the timers in step with the server (extra time from the exam cell shows up here).
  useEffect(() => {
    if (!token || !inProgress) return;
    const t = window.setInterval(() => void loadState(token), 30_000);
    return () => window.clearInterval(t);
  }, [token, inProgress, loadState]);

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
    enterFullscreen(); // must run inside the click, before any await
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
      // The exam cell may have given extra time: pick up the new end time from the server.
      if (auto) void loadState(token);
    } finally {
      setSubmitting(false);
    }
  }, [token, submitting, applyState, loadState]);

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
    setConfirmFinish(false);
    quietUntil.current = Date.now() + 4000;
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
        <StreExamWaiting candidate={candidate} rechecking={rechecking} onRecheck={recheckEligibility} />
      </StreShell>
    );
  }

  if (!exam || exam.status === "not_started") {
    const pattern = candidate?.pattern ?? null;
    const negMark = Number(exam?.negative_marking ?? pattern?.negative_marking ?? 0);
    const questionCount = exam?.questions.length || pattern?.question_count || 0;
    const totalMarks = pattern && Number(pattern.total_marks) > 0 ? pattern.total_marks : exam?.total_marks ? String(exam.total_marks) : "";
    const negText = !exam && !pattern ? "—" : negMark > 0 ? `−${negMark} mark for each wrong answer` : "No negative marking";
    const steps = [
      { key: "confirm", label: "Your details" },
      { key: "pattern", label: "Exam pattern" },
      { key: "instructions", label: "Instructions" },
      { key: "check", label: "Device check" },
    ] as const;
    const stepIndex = steps.findIndex((s) => s.key === wizardStep);

    const sectionLimits = exam?.section_time_limits ? Object.entries(exam.section_time_limits) : [];
    const sectionRows = pattern?.sections.length ? pattern.sections : sectionLimits.map(([label, minutes]) => ({ label, questions: 0, marks: "", minutes }));
    const durationMinutes = pattern?.duration_minutes ?? null;
    const firstName = (candidate?.full_name || "").split(" ")[0];
    const stepHints: Record<string, string> = { confirm: "Check it is you", pattern: "Marks & timing", instructions: "Rules of the exam", check: "Camera, mic, internet" };

    return (
      <main className="min-h-dvh bg-[#f6f7fb] px-4 py-6 sm:px-6 sm:py-8">
        <div className="mx-auto w-full max-w-6xl">
          <section className="light-hero relative isolate mb-5 overflow-hidden rounded-[28px] bg-[#0e172a] px-6 py-8 text-white sm:px-10 sm:py-10">
            <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-indigo-500/30 blur-3xl" />
            <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-fuchsia-400/15 blur-3xl" />
            <p className="relative text-xs font-bold uppercase tracking-[.2em] text-indigo-200">Online exam{candidate?.exam_title ? ` · ${candidate.exam_title}` : ""}</p>
            <h1 className="relative mt-3 text-3xl font-semibold tracking-tight sm:text-5xl">{firstName ? `Ready to start, ${firstName}?` : "Ready to start?"}</h1>
            <p className="relative mt-3 max-w-2xl text-base leading-7 text-slate-300 sm:text-lg">Finish these 4 short steps. Once you click Start, your timer begins and cannot be paused.</p>
          </section>

          <ol className="mb-5 grid grid-cols-2 gap-2 rounded-[24px] border border-slate-200 bg-white p-3 shadow-sm sm:grid-cols-4 sm:p-4">
            {steps.map((s, index) => (
              <li key={s.key} className={`flex items-center gap-3 rounded-2xl px-3 py-2.5 ${index === stepIndex ? "bg-indigo-50 ring-1 ring-indigo-200" : ""}`}>
                <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full text-sm font-bold ${index < stepIndex ? "bg-emerald-600 text-white" : index === stepIndex ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-500"}`}>{index < stepIndex ? <Icon name="check" size={16} /> : index + 1}</span>
                <span className="min-w-0"><span className="block truncate text-sm font-semibold text-slate-900">{s.label}</span><span className="block truncate text-xs text-slate-500">{index < stepIndex ? "Done" : stepHints[s.key]}</span></span>
              </li>
            ))}
          </ol>

          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start">
          <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
            <div className="space-y-6 p-6 sm:p-9">
              {wizardStep === "confirm" && (
                <>
                  <div><h2 className="text-2xl font-semibold text-slate-900">Confirm your details</h2><p className="mt-1 text-base text-slate-600">Please check that these details are yours before you continue.</p></div>
                  <div className="flex flex-col gap-6 rounded-2xl border border-slate-200 bg-slate-50/60 p-5 sm:flex-row sm:items-start">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    {candidate?.photo_url && <img src={candidate.photo_url} alt="Candidate photo" className="h-40 w-32 shrink-0 rounded-xl border border-slate-200 object-cover" />}
                    <dl className="grid flex-1 grid-cols-1 gap-4 sm:grid-cols-2">
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Name</dt><dd className="mt-1 text-lg font-semibold text-slate-900">{candidate?.full_name || "—"}</dd></div>
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Roll number</dt><dd className="mt-1 font-mono text-lg font-semibold text-indigo-700">{candidate?.roll_no || candidate?.registration_no || "—"}</dd></div>
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Registration number</dt><dd className="mt-1 font-mono text-base font-semibold text-slate-900">{candidate?.registration_no || "—"}</dd></div>
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Exam</dt><dd className="mt-1 text-base font-semibold text-slate-900">{candidate?.exam_title || "—"}</dd></div>
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      {candidate?.signature_url && <div className="sm:col-span-2"><dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Signature</dt><dd className="mt-1"><img src={candidate.signature_url} alt="Candidate signature" className="h-14 w-44 rounded-lg border border-slate-200 bg-white object-contain" /></dd></div>}
                    </dl>
                  </div>
                  <p className="text-sm text-slate-500">If anything here is wrong, do not start. Use &ldquo;Report a problem&rdquo; and the exam cell will help you.</p>
                  <button type="button" onClick={() => setWizardStep("pattern")} disabled={!candidate} className="btn-primary w-full !py-3.5 text-base">{!candidate ? <Spinner /> : "Yes, this is me — Next"}</button>
                </>
              )}

              {wizardStep === "pattern" && (
                <>
                  <div><h2 className="text-2xl font-semibold text-slate-900">Exam pattern &amp; marking scheme</h2><p className="mt-1 text-base text-slate-600">How your answers are marked.</p></div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    {[
                      { icon: "exam", label: "Questions", value: questionCount ? `${questionCount} questions` : "—", tone: "slate" },
                      { icon: "award", label: "Total marks", value: totalMarks ? `${totalMarks} marks` : "—", tone: "slate" },
                      { icon: "check", label: "Correct answer", value: "Marks shown with each question", tone: "green" },
                      { icon: "shield", label: "Wrong answer", value: negText, tone: negMark > 0 ? "amber" : "slate" },
                    ].map((c) => (
                      <div key={c.label} className={`flex items-start gap-4 rounded-2xl border p-5 ${c.tone === "green" ? "border-emerald-200 bg-emerald-50" : c.tone === "amber" ? "border-amber-200 bg-amber-50" : "border-slate-200 bg-slate-50/60"}`}>
                        <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${c.tone === "green" ? "bg-emerald-100 text-emerald-700" : c.tone === "amber" ? "bg-amber-100 text-amber-700" : "bg-indigo-100 text-indigo-700"}`}><Icon name={c.icon} size={20} /></span>
                        <div><p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{c.label}</p><p className="mt-1 text-base font-semibold text-slate-900">{c.value}</p></div>
                      </div>
                    ))}
                  </div>
                  <div className="rounded-2xl border border-slate-200 p-5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Unanswered questions</p>
                    <p className="mt-1 text-base font-semibold text-slate-900">0 marks — no penalty for leaving a question blank</p>
                  </div>
                  {sectionRows.length > 0 && (
                    <div className="rounded-2xl border border-indigo-200 bg-indigo-50/60 p-5">
                      <div className="flex flex-wrap items-baseline justify-between gap-2"><p className="text-xs font-semibold uppercase tracking-wider text-indigo-700">Sections</p>{durationMinutes ? <p className="text-sm font-semibold text-indigo-900">Total time: {durationMinutes} min</p> : null}</div>
                      <ul className="mt-3 space-y-2">{sectionRows.map((row, i) => <li key={row.label} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-xl bg-white px-4 py-3 text-sm"><span className="font-semibold text-slate-900">{i + 1}. {row.label}</span><span className="flex shrink-0 gap-3 text-slate-600">{row.questions > 0 && <span><b className="text-slate-900">{row.questions}</b> questions</span>}{row.marks && <span><b className="text-slate-900">{row.marks}</b> marks</span>}{row.minutes ? <span className="font-semibold text-indigo-700">{row.minutes} min</span> : null}</span></li>)}</ul>
                      <p className="mt-3 text-sm text-indigo-900">Each section closes when its time ends, and the next one starts.</p>
                    </div>
                  )}
                  <div className="flex gap-3"><button type="button" onClick={() => setWizardStep("confirm")} className="btn-ghost !py-3.5">Back</button><button type="button" onClick={() => setWizardStep("instructions")} className="btn-primary flex-1 !py-3.5 text-base">Next</button></div>
                </>
              )}

              {wizardStep === "instructions" && (
                <>
                  <div><h2 className="text-2xl font-semibold text-slate-900">Instructions &amp; declaration</h2><p className="mt-1 text-base leading-7 text-slate-600">Read these carefully. {sectionRows.length > 0 ? "Each section has its own timer; when it ends, the exam moves to the next section." : "The exam timer cannot be paused."}</p></div>
                  <ol className="space-y-3">
                    {[
                      ["Same device", "Use this device for the whole exam. Do not switch devices after starting."],
                      ["No outside help", "Do not use Bluetooth, a second device, another person's help or other software."],
                      ["Camera on", "Keep your face clearly visible. Camera photos are taken from time to time."],
                      ["Warnings", "Face not visible, another person on camera, or leaving the window or full screen gives a warning. After 5 warnings, the next one submits your exam."],
                      ["Full screen", "The exam opens in full screen. If you leave it, the questions are hidden until you return."],
                      ["Connection", "If you lose connection, open this same link again. Your answers are saved and the timer keeps running."],
                      ["Submission", "There is no submit button. Answers save as you choose them, and the exam submits itself when the time is over."],
                    ].map(([title, text], i) => (
                      <li key={title} className="flex gap-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4">
                        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-indigo-600 text-sm font-bold text-white">{i + 1}</span>
                        <span><span className="block text-base font-semibold text-slate-900">{title}</span><span className="mt-0.5 block text-sm leading-6 text-slate-600">{text}</span></span>
                      </li>
                    ))}
                  </ol>
                  <label className={`flex cursor-pointer items-start gap-3 rounded-2xl border-2 p-4 text-sm leading-6 transition ${instructionsAccepted ? "border-indigo-500 bg-indigo-50 text-slate-800" : "border-slate-200 bg-white text-slate-700"}`}><input type="checkbox" className="mt-1 h-5 w-5 shrink-0 accent-indigo-600" checked={instructionsAccepted} onChange={(event) => setInstructionsAccepted(event.target.checked)} /><span>I have read and understood all the instructions. I will take the exam by myself and will not use Bluetooth, unauthorized hardware or software, another device, or anyone&rsquo;s help.</span></label>
                  <div className="flex gap-3"><button type="button" onClick={() => setWizardStep("pattern")} className="btn-ghost !py-3.5">Back</button><button type="button" onClick={() => setWizardStep("check")} disabled={!instructionsAccepted} className="btn-primary flex-1 !py-3.5 text-base">Next</button></div>
                </>
              )}

              {wizardStep === "check" && (
                <>
                  <div><h2 className="text-2xl font-semibold text-slate-900">Device check</h2><p className="mt-1 text-base text-slate-600">We check your camera, microphone and internet before the exam begins.</p></div>
                  {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
                  {camera ? (
                    <div role="status" className="flex items-start gap-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-emerald-900">
                      <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-emerald-600 text-white"><Icon name="check" size={22} strokeWidth={2.4} /></span>
                      <span><span className="block text-lg font-semibold">All checks passed</span><span className="mt-0.5 block text-sm leading-6">Camera, microphone and connection are working. Your microphone is off. Camera photos begin after you start.</span></span>
                    </div>
                  ) : <StreSystemCheck confirm={confirmCheck} onReady={setCamera} />}
                  <div className="flex gap-3"><button type="button" onClick={() => setWizardStep("instructions")} className="btn-ghost !py-3.5">Back</button><button type="button" onClick={() => void start()} disabled={starting || !camera || !instructionsAccepted} className="btn-primary flex-1 !py-3.5 text-base">{starting ? <Spinner /> : "Start exam"}</button></div>
                </>
              )}
            </div>
          </section>

          <aside className="space-y-4 lg:sticky lg:top-6">
            <div className="rounded-[24px] border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Candidate</p>
              <div className="mt-3 flex items-center gap-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {candidate?.photo_url ? <img src={candidate.photo_url} alt="" className="h-14 w-12 shrink-0 rounded-lg border border-slate-200 object-cover" /> : <span className="grid h-14 w-12 shrink-0 place-items-center rounded-lg bg-slate-100 text-slate-400"><Icon name="student" size={20} /></span>}
                <div className="min-w-0"><p className="truncate text-base font-semibold text-slate-900">{candidate?.full_name || "—"}</p><p className="font-mono text-sm text-indigo-700">{candidate?.roll_no || candidate?.registration_no || ""}</p></div>
              </div>
            </div>
            <div className="rounded-[24px] border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Exam at a glance</p>
              <dl className="mt-3 space-y-2.5 text-sm">
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Questions</dt><dd className="font-semibold text-slate-900">{questionCount || "—"}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Total marks</dt><dd className="font-semibold text-slate-900">{totalMarks || "—"}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Negative marking</dt><dd className="font-semibold text-slate-900">{!exam && !pattern ? "—" : negMark > 0 ? `−${negMark} per wrong` : "None"}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Sections</dt><dd className="font-semibold text-slate-900">{sectionRows.length || "—"}</dd></div>
                {durationMinutes ? <div className="flex justify-between gap-3"><dt className="text-slate-500">Total time</dt><dd className="font-semibold text-slate-900">{durationMinutes} min</dd></div> : null}
              </dl>
            </div>
            <div className="space-y-2 rounded-[24px] border border-indigo-100 bg-indigo-50/60 p-5">
              <p className="text-sm font-semibold text-indigo-900">Need help?</p>
              <p className="text-xs leading-5 text-indigo-900/80">If something does not work, tell the exam cell before you start.</p>
              {issuePanel}{!issueOpen && !issueSent && <button type="button" className="w-full rounded-xl border border-indigo-200 bg-white px-3 py-2.5 text-sm font-semibold text-indigo-800 hover:bg-indigo-50" onClick={() => setIssueOpen(true)}>Report a problem</button>}
            </div>
          </aside>
          </div>
        </div>
      </main>
    );
  }

  if (exam.status === "submitted" || exam.status === "auto_submitted") {
    const all = exam.questions;
    const answered = all.filter((item) => item.selected_option_id).length;
    const markedCount = all.filter((item) => marked.includes(item.id)).length;
    const reason = exam.auto_submit_reason
      ? `Submitted automatically after ${exam.warning_count} warnings for suspicious activity.`
      : exam.status === "auto_submitted" ? "Submitted automatically when the time was over." : "";
    return (
      <main className="min-h-dvh bg-[#f6f7fb] px-4 py-6 sm:px-6 sm:py-10">
        <div className="mx-auto w-full max-w-6xl space-y-5">
          <section className="relative isolate overflow-hidden rounded-[28px] border border-emerald-200 bg-gradient-to-br from-emerald-50 via-white to-teal-50 px-6 py-9 text-center shadow-xl shadow-slate-200/70 sm:px-10 sm:py-12">
            <span className="mx-auto grid h-16 w-16 place-items-center rounded-full bg-emerald-600 text-white shadow-lg shadow-emerald-600/30"><Icon name="check" size={30} strokeWidth={2.4} /></span>
            <h1 className="mt-5 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Your exam is submitted</h1>
            <p className="mx-auto mt-3 inline-flex items-center gap-2 rounded-full bg-slate-900 px-4 py-1.5 text-sm font-semibold text-white"><Icon name="lock" size={14} />Your assessment is closed</p>
            <p className="mx-auto mt-4 max-w-xl text-base leading-7 text-slate-600">Your answers are saved with the exam cell. You cannot open or change this exam again. Results will be announced by the exam cell.</p>
            {reason && <p className={`mx-auto mt-4 max-w-xl rounded-xl px-4 py-2.5 text-sm font-medium ${exam.auto_submit_reason ? "bg-red-50 text-red-800 ring-1 ring-red-200" : "bg-amber-50 text-amber-900 ring-1 ring-amber-200"}`}>{reason}</p>}
            <div className="mx-auto mt-6 max-w-3xl rounded-2xl border border-slate-200 bg-white/80 px-4 py-3 text-sm text-slate-700">
              <p className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5">
                {groupBySection(all).map((g) => {
                  const done = g.questions.filter((item) => item.selected_option_id).length;
                  return <span key={g.key}><b className="text-slate-900">{g.label.split(" — ")[0]}</b>: {done}/{g.questions.length}</span>;
                })}
              </p>
              <p className="mt-2 flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5 border-t border-slate-100 pt-2">
                <span>Total attempted <b className="text-emerald-700">{answered}</b>/{all.length}</span>
                <span>Marked for review <b className="text-violet-700">{markedCount}</b></span>
                <span>Left <b className="text-red-600">{all.length - answered}</b></span>
              </p>
            </div>
            {feedbackDone && <p className="mt-5 text-sm font-medium text-emerald-800">Thank you for your feedback.</p>}
          </section>

          {!feedbackDone && (
            <section className="mx-auto max-w-2xl rounded-[28px] border border-slate-200 bg-white p-5 shadow-xl shadow-slate-200/70 sm:p-7">
              <h2 className="mb-4 text-xl font-semibold text-slate-900">Tell us about your exam</h2>
              <StreExamFeedback token={token} onDone={markFeedbackDone} />
            </section>
          )}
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
  const totalSeconds = exam.started_at && exam.ends_at ? Math.max(1, (new Date(exam.ends_at).getTime() - new Date(exam.started_at).getTime()) / 1000) : Math.max(1, remaining ?? 1);
  const negMark = Number(exam.negative_marking ?? 0);

  return (
    <main className="min-h-dvh bg-[#f6f7fb] pb-16">
      {(faceStatus === "none" || faceStatus === "multiple") && fullscreen && !warning && !confirmFinish && (
        <div role="alert" className="fixed inset-x-0 top-1/3 z-[80] mx-auto w-[min(92vw,34rem)] rounded-3xl border-2 border-red-500 bg-white p-6 text-center shadow-2xl shadow-red-900/30">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-red-100 text-red-600 motion-safe:animate-pulse"><Icon name="eye" size={26} /></span>
          <h2 className="mt-3 text-xl font-semibold text-red-700">{faceStatus === "none" ? "We cannot see your face" : "More than one person is on camera"}</h2>
          <p className="mt-2 text-sm leading-6 text-slate-700">{faceStatus === "none"
            ? `Sit in front of the camera with your face clearly visible. If your face stays out of view for ${Math.round(NO_FACE_MS / 1000)} seconds, a warning is counted.`
            : "Only you may be on camera. Ask the other person to move away now, or a warning is counted."}</p>
        </div>
      )}
      <StreCameraMonitor camera={camera} token={token} />
      {confirmFinish && fullscreen && (
        <div role="alertdialog" aria-modal="true" aria-labelledby="finish-title" className="fixed inset-0 z-[90] grid place-items-center bg-slate-950/70 p-6">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 text-center shadow-2xl">
            <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-indigo-100 text-indigo-700"><Icon name="arrow" size={24} /></span>
            <h2 id="finish-title" className="mt-4 text-xl font-semibold text-slate-900">Finish this section?</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">You cannot come back to it. Unanswered questions in it stay blank, and the next section&rsquo;s timer starts.</p>
            <div className="mt-6 flex gap-3">
              <button type="button" autoFocus onClick={() => setConfirmFinish(false)} className="btn-ghost flex-1 !py-3">Keep working</button>
              <button type="button" onClick={() => void finishSection()} className="btn-primary flex-1 !py-3">Finish section</button>
            </div>
          </div>
        </div>
      )}
      {warning && fullscreen && (
        <div role="alertdialog" aria-modal="true" aria-labelledby="warn-title" className="fixed inset-0 z-[90] grid place-items-center bg-slate-950/70 p-6">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 text-center shadow-2xl">
            <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-red-100 text-red-600"><Icon name="shield" size={26} /></span>
            <h2 id="warn-title" className="mt-4 text-xl font-semibold text-slate-900">Warning {warning.count} of {warning.max}</h2>
            <p className="mt-2 text-sm font-medium text-red-700">{warning.message}</p>
            <p className="mt-2 text-sm leading-6 text-slate-600">{warning.count >= warning.max ? "This was your last warning. One more and your exam is submitted automatically." : `After ${warning.max} warnings, the next one submits your exam automatically.`}</p>
            <button type="button" autoFocus onClick={() => setWarning(null)} className="btn-primary mt-6 w-full !py-3">I understand</button>
          </div>
        </div>
      )}
      {!fullscreen && (
        <div role="alertdialog" aria-modal="true" aria-labelledby="fs-title" className="fixed inset-0 z-[100] grid place-items-center bg-slate-950 p-6 text-center text-white">
          <div className="max-w-md">
            <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-amber-500/20 text-amber-300"><Icon name="shield" size={26} /></span>
            <h2 id="fs-title" className="mt-4 text-2xl font-semibold">Return to full screen</h2>
            <p className="mt-2 text-sm leading-6 text-slate-300">The exam must stay in full screen. Your questions are hidden until you go back. Your timer is still running: {formatClock(remaining ?? 0)} left.</p>
            <button type="button" autoFocus onClick={enterFullscreen} className="btn-primary mt-6 w-full !py-3">Go back to full screen</button>
          </div>
        </div>
      )}
      <header className={`sticky top-0 z-10 border-b px-4 py-3 shadow-sm sm:px-6 ${low ? "border-red-200 bg-red-50" : "border-slate-200 bg-white"}`}>
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
          <StreProctorCam camera={camera} onWarning={(kind) => reportWarning.current(kind)} onStatus={setFaceStatus} />
          <div className="min-w-0">
            <p className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <span className="h-2 w-2 shrink-0 rounded-full bg-red-600 motion-safe:animate-pulse" />
              Camera monitoring is active
              {(exam.warning_count ?? 0) > 0 && <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-700">Warnings {exam.warning_count}/{exam.max_warnings ?? 5}</span>}
            </p>
            <p className="mt-0.5 text-sm text-slate-600"><b className="text-slate-900">{answeredCount}</b> of {questions.length} answered{negMark > 0 ? ` · −${negMark} for each wrong answer` : ""}</p>
          </div>
          </div>
          <div className="flex items-center gap-4 sm:gap-6">
            <div className="border-r border-slate-200 pr-4 sm:pr-6"><ConnectionStatus /></div>
            {exam.active_section_label && exam.section_remaining_seconds !== null && (
              <div className="hidden border-r border-slate-200 pr-4 sm:block sm:pr-6">
                <TimerRing remaining={sectionRemaining} total={60 * Number(exam.section_time_limits?.[exam.active_section_label] ?? 0) || (exam.section_remaining_seconds ?? 0)} label={`Section ${exam.section_number}/${exam.section_count} time`} />
              </div>
            )}
            <TimerRing remaining={remaining} total={totalSeconds} label="Total time left" />
          </div>
        </div>
        {exam.active_section_label && exam.section_remaining_seconds !== null && <div className="mx-auto mt-3 flex max-w-6xl items-center justify-between rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2 text-xs font-semibold text-indigo-900"><span>Section {exam.section_number} of {exam.section_count}: {exam.active_section_label}</span><span className="tabular-nums sm:hidden">Section time {formatClock(sectionRemaining ?? 0)}</span></div>}
      </header>

      <div className="mx-auto mt-5 grid max-w-6xl gap-5 px-4 sm:px-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <section className="rounded-[28px] border border-slate-200 bg-white p-5 shadow-xl shadow-slate-200/70 sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-3">
              <span className="grid h-11 min-w-11 place-items-center rounded-2xl bg-indigo-600 px-2 text-base font-bold text-white">Q{questions.indexOf(q) + 1}</span>
              <div><p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">{q.subject || "Shared questions"} · {q.section || "General"}</p><p className="mt-0.5 text-xs font-semibold text-slate-500">Question {currentIndex + 1} of {activeQuestions.length} in this section</p></div>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="rounded-full bg-emerald-100 px-2.5 py-1 font-semibold text-emerald-800">+{q.marks} if correct</span>
              {negMark > 0 && <span className="rounded-full bg-amber-100 px-2.5 py-1 font-semibold text-amber-800">−{negMark} if wrong</span>}
            </div>
          </div>
          <p className="mt-6 whitespace-pre-line text-xl font-medium leading-relaxed text-slate-900 sm:text-2xl">{q.text}</p>
          <div className="mt-6 space-y-3">
            {q.options.map((opt, oi) => {
              const chosen = q.selected_option_id === opt.id;
              return (
                <label key={opt.id} className={`flex cursor-pointer items-center gap-4 rounded-2xl border-2 p-4 text-base transition sm:text-lg ${chosen ? "border-indigo-500 bg-indigo-50" : "border-slate-200 hover:border-indigo-300 hover:bg-slate-50"}`}>
                  <input type="radio" name={`q-${q.id}`} checked={chosen} onChange={() => void selectOption(q.id, opt.id)} className="sr-only" />
                  <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full border-2 text-sm font-bold ${chosen ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-300 text-slate-600"}`}>{OPTION_LETTERS[oi] ?? oi + 1}</span>
                  <span className="text-slate-800">{opt.text}</span>
                  {saving === q.id && chosen && <Spinner className="ml-auto" />}
                </label>
              );
            })}
          </div>
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-5">
            <button type="button" onClick={() => setCurrent((c) => Math.max(0, c - 1))} disabled={currentIndex === 0} className="btn-ghost">Previous</button>
            <button type="button" onClick={() => toggleMarked(q.id)} className={`rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${marked.includes(q.id) ? "border-violet-500 bg-violet-600 text-white" : "border-violet-200 bg-violet-50 text-violet-800 hover:bg-violet-100"}`}>{marked.includes(q.id) ? "Marked for review ✓" : "Mark for review"}</button>
            {currentIndex < activeQuestions.length - 1 ? (
              <button type="button" onClick={() => setCurrent((c) => Math.min(activeQuestions.length - 1, c + 1))} className="btn-primary">Save &amp; next</button>
            ) : (
              exam.section_number && exam.section_count > exam.section_number ? <button type="button" onClick={() => setConfirmFinish(true)} disabled={submitting || saving !== null} className="btn-primary">{submitting ? <Spinner /> : "Finish section and continue"}</button> : <span className="text-right text-xs font-medium text-slate-500">Last question. You can still review your answers. The exam submits itself when the time is over.</span>
            )}
          </div>
        </section>

        <aside className="space-y-4 lg:sticky lg:top-28 lg:self-start">
          <div className="rounded-[28px] border border-slate-200 bg-white p-4 shadow-xl shadow-slate-200/70 sm:p-5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-600">Question palette</p>
              <span className="text-xs font-semibold text-slate-500">{answeredCount}/{questions.length} done</span>
            </div>
            <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${questions.length ? (answeredCount / questions.length) * 100 : 0}%` }} />
            </div>
            {(() => {
              const groups = groupBySection(questions);
              const activeAt = exam.active_section_key ? groups.findIndex((g) => g.key === exam.active_section_key) : -1;
              const counts = { answered: 0, notAnswered: 0, marked: 0, notVisited: 0 };
              for (const item of questions) {
                if (marked.includes(item.id)) counts.marked += 1;
                if (item.selected_option_id) counts.answered += 1;
                else if (visited.includes(item.id)) counts.notAnswered += 1;
                else counts.notVisited += 1;
              }
              return (
                <>
                  <div className="mt-4 max-h-[46vh] space-y-4 overflow-y-auto pr-1">
                    {groups.map((g, gi) => {
                      const open = activeAt === -1 || gi === activeAt;
                      const state = activeAt === -1 ? "" : gi < activeAt ? "Closed" : gi === activeAt ? "Now" : "Up next";
                      const done = g.questions.filter((item) => item.selected_option_id).length;
                      return (
                        <div key={g.key}>
                          <div className="mb-2 flex items-center justify-between gap-2">
                            <p className="truncate text-xs font-semibold text-slate-800">{g.label}</p>
                            <span className="flex shrink-0 items-center gap-1.5 text-[11px] text-slate-500">{done}/{g.questions.length}{state && <span className={`rounded-full px-2 py-0.5 font-semibold ${state === "Now" ? "bg-indigo-100 text-indigo-700" : "bg-slate-100 text-slate-500"}`}>{state}</span>}</span>
                          </div>
                          <div className="grid grid-cols-5 gap-2">
                            {g.questions.map((item) => {
                              const n = questions.indexOf(item) + 1;
                              const isCurrent = item.id === q.id;
                              const isMarked = marked.includes(item.id);
                              const tone = item.selected_option_id
                                ? isMarked ? "bg-violet-600 text-white" : "bg-emerald-500 text-white"
                                : isMarked ? "bg-violet-100 text-violet-800 ring-1 ring-violet-300"
                                : visited.includes(item.id) ? "bg-red-500 text-white" : "bg-white text-slate-600 ring-1 ring-slate-300";
                              return (
                                <button
                                  key={item.id}
                                  type="button"
                                  disabled={!open}
                                  title={!open ? (state === "Closed" ? "This section is closed" : "Opens when this section starts") : undefined}
                                  onClick={() => setCurrent(activeQuestions.indexOf(item))}
                                  className={`relative grid h-10 place-items-center rounded-xl text-sm font-bold transition disabled:cursor-not-allowed disabled:opacity-40 ${tone} ${isCurrent ? "outline outline-2 outline-offset-2 outline-indigo-600" : ""}`}
                                >
                                  {n}
                                  {item.selected_option_id && isMarked && <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-emerald-400 ring-2 ring-white" />}
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                  <div className="mt-4 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-600">
                    <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-emerald-500" />Answered ({counts.answered})</span>
                    <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-red-500" />Not answered ({counts.notAnswered})</span>
                    <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-violet-600" />Marked for review ({counts.marked})</span>
                    <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded bg-white ring-1 ring-slate-300" />Not visited ({counts.notVisited})</span>
                  </div>
                </>
              );
            })()}
            <p className="mt-4 flex items-start gap-2 rounded-xl bg-indigo-50 p-3 text-xs leading-5 text-indigo-900"><Icon name="clock" size={14} className="mt-0.5 shrink-0" />Your answers are saved as you choose them. Marked questions still count if answered. The exam is submitted automatically when the time is over.</p>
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
