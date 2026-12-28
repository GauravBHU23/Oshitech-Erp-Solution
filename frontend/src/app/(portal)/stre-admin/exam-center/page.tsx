"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/lib/toast";
import { fieldErrors } from "@/lib/validation";
import { testWindowNow } from "@/lib/streExamWindow";
import TimeInput from "@/components/TimeInput";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreReadinessPanel, { type Readiness } from "@/components/StreReadinessPanel";

/** One place for an STRE exam: key settings, can-candidates-start check, live counts and every exam section. */

type Exam = {
  id: string; title: string; code: string; exam_date: string; last_date: string; exam_date_note: string;
  online_window_start: string | null; online_window_end: string | null; online_duration_minutes: number;
  registration_open: boolean; online_exam_open: boolean; admit_card_open: boolean; results_published: boolean;
  registration_count: number;
};
type Monitor = { counts: Record<string, number>; readiness?: Readiness[] };
type Form = { exam_date: string; last_date: string; online_window_start: string; online_window_end: string; online_duration_minutes: string; registration_open: boolean; online_exam_open: boolean; admit_card_open: boolean };

const SECTIONS = [
  { href: "/manage/stre-exams", icon: "settings", title: "Exams & Fees", text: "All settings: fee, venue, instructions, marks, sections" },
  { href: "/stre-admin/registrations", icon: "users", title: "Registrations", text: "Candidates, payments, admit cards, candidate login" },
  { href: "/manage/stre-exam-slots", icon: "calendar", title: "Exam slots", text: "Time slots candidates choose" },
  { href: "/stre-admin/questions", icon: "book", title: "Question bank", text: "Online exam questions and options" },
  { href: "/manage/stre-subjects", icon: "layers", title: "Subjects", text: "Subjects offered in the exam" },
  { href: "/stre-admin/online-monitor", icon: "eye", title: "Online monitor", text: "Live candidates, disconnects and issues" },
  { href: "/stre-admin/attendance", icon: "check", title: "Attendance", text: "Mark attendance at the centre" },
  { href: "/stre-admin/results", icon: "award", title: "Results & merit", text: "Marks, ranks and publishing" },
  { href: "/manage/stre-notices", icon: "megaphone", title: "Notices", text: "Public STRE notices" },
  { href: "/stre-admin/feedback", icon: "star", title: "Feedback", text: "Candidate feedback after the exam" },
  { href: "/stre-admin/support", icon: "ticket", title: "Support", text: "Candidate support requests" },
] as const;

const hhmm = (value: string | null) => (value || "").slice(0, 5);
const toForm = (e: Exam): Form => ({
  exam_date: e.exam_date || "", last_date: e.last_date || "", online_window_start: hhmm(e.online_window_start), online_window_end: hhmm(e.online_window_end),
  online_duration_minutes: String(e.online_duration_minutes ?? ""), registration_open: !!e.registration_open, online_exam_open: !!e.online_exam_open, admit_card_open: !!e.admit_card_open,
});

export default function ExamCenterPage() {
  const [exams, setExams] = useState<Exam[]>([]);
  const [examId, setExamId] = useState("");
  const [form, setForm] = useState<Form | null>(null);
  const [monitor, setMonitor] = useState<Monitor | null>(null);
  const [saving, setSaving] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const loadExams = useCallback(async (keep?: string) => {
    try {
      const data = await api<{ results: Exam[] }>("/stre/admin/exams/?page_size=200");
      setExams(data.results);
      const pick = data.results.find((e) => e.id === keep) ?? data.results[0];
      if (pick) { setExamId(pick.id); setForm(toForm(pick)); }
    } catch (e) { toast.error(e instanceof ApiError ? e.message : "Could not load exams."); }
  }, []);
  useEffect(() => { void loadExams(); }, [loadExams]);

  const loadMonitor = useCallback(async () => {
    if (!examId) return;
    try { setMonitor(await api<Monitor>(`/stre/admin/online-monitor/?exam=${encodeURIComponent(examId)}`, { silent: true })); }
    catch { /* counts are optional; settings still work */ }
  }, [examId]);
  useEffect(() => {
    void loadMonitor();
    const t = window.setInterval(() => { if (document.visibilityState === "visible") void loadMonitor(); }, 15_000);
    return () => window.clearInterval(t);
  }, [loadMonitor]);

  const exam = exams.find((e) => e.id === examId);
  const readiness = monitor?.readiness?.find((r) => r.exam_id === examId);
  const counts = monitor?.counts ?? {};
  const dirty = !!(exam && form && JSON.stringify(toForm(exam)) !== JSON.stringify(form));

  const choose = (id: string) => {
    if (dirty && !window.confirm("You have unsaved changes. Switch exam and lose them?")) return;
    const next = exams.find((e) => e.id === id);
    setExamId(id); setForm(next ? toForm(next) : null); setMonitor(null); setErrors({});
  };
  const set = <K extends keyof Form>(key: K, value: Form[K]) => { setForm((f) => f && { ...f, [key]: value }); setErrors((e) => ({ ...e, [key]: "" })); };

  const save = async () => {
    if (!exam || !form) return;
    const e: Record<string, string> = {};
    if (!form.exam_date) e.exam_date = "Choose the exam date.";
    if (!form.last_date) e.last_date = "Choose the last date to register.";
    else if (form.exam_date && form.last_date > form.exam_date) e.last_date = "The last date to register must be on or before the exam date.";
    if (!!form.online_window_start !== !!form.online_window_end) e.online_window_end = "Set both start and end, or leave both empty.";
    else if (form.online_window_start && form.online_window_end <= form.online_window_start) e.online_window_end = "End must be after start.";
    const minutes = Number(form.online_duration_minutes);
    if (!Number.isInteger(minutes) || minutes < 1) e.online_duration_minutes = "Enter the duration in minutes.";
    if (Object.keys(e).length) { setErrors(e); toast.error("Please correct the fields marked in red."); return; }
    setSaving(true);
    try {
      await api(`/stre/admin/exams/${exam.id}/`, { method: "PATCH", body: {
        exam_date: form.exam_date, last_date: form.last_date, online_window_start: form.online_window_start || null, online_window_end: form.online_window_end || null,
        online_duration_minutes: minutes, registration_open: form.registration_open, online_exam_open: form.online_exam_open, admit_card_open: form.admit_card_open,
      } });
      toast.success("Exam settings saved.");
      await loadExams(exam.id);
      await loadMonitor();
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(err instanceof ApiError ? err.message : "Could not save the settings.");
    } finally { setSaving(false); }
  };

  // Test runs move the dates to today; keep the real ones so they can be put back in one click.
  const savedKey = exam ? `stre-real-dates-${exam.id}` : "";
  const [realDates, setRealDates] = useState<{ exam_date: string; last_date: string; online_window_start: string; online_window_end: string } | null>(null);
  useEffect(() => {
    if (!savedKey) { setRealDates(null); return; }
    try { setRealDates(JSON.parse(localStorage.getItem(savedKey) || "null")); } catch { setRealDates(null); }
  }, [savedKey]);
  const fillTest = () => {
    if (!form) return;
    const t = testWindowNow();
    if (!realDates && exam && exam.exam_date !== t.exam_date) {
      const real = { exam_date: exam.exam_date, last_date: exam.last_date, online_window_start: hhmm(exam.online_window_start), online_window_end: hhmm(exam.online_window_end) };
      localStorage.setItem(savedKey, JSON.stringify(real));
      setRealDates(real);
    }
    setForm((f) => f && { ...f, ...t, last_date: f.last_date > t.exam_date ? t.exam_date : f.last_date, online_exam_open: true });
    setErrors({});
    toast.info("Filled today’s date and a window starting now (last date to register set to today too). Press Save to apply.");
  };
  const restoreReal = () => {
    if (!realDates) return;
    setForm((f) => f && { ...f, ...realDates });
    localStorage.removeItem(savedKey);
    setRealDates(null);
    setErrors({});
    toast.info("Real dates filled back in. Press Save to apply.");
  };

  const err = (k: string) => errors[k] ? <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors[k]}</span> : null;
  const toggle = (key: "registration_open" | "online_exam_open" | "admit_card_open", label: string, hint: string) => form && <label className="flex cursor-pointer items-start justify-between gap-3 rounded-xl border border-slate-200 p-3 hover:border-indigo-200">
    <span><b className="block text-sm font-semibold text-slate-800">{label}</b><span className="block text-xs text-slate-500">{hint}</span></span>
    <input type="checkbox" role="switch" className="mt-1 h-5 w-9 shrink-0 accent-indigo-600" checked={form[key]} onChange={(e) => set(key, e.target.checked)} />
  </label>;

  return <div className="space-y-5">
    <header className="portal-admin-heading flex flex-wrap items-end gap-3">
      <div className="mr-auto"><p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">STRE exam</p><h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Exam control center</h1><p className="mt-1.5 text-sm text-slate-500">Everything for one exam in one place: date and timing, switches, can-candidates-start check, live counts and all exam sections.</p></div>
      <label className="text-xs font-medium text-slate-600">Exam<select className="input mt-1.5 min-w-64" value={examId} onChange={(e) => choose(e.target.value)}>{exams.length === 0 && <option value="">Loading…</option>}{exams.map((e) => <option key={e.id} value={e.id}>{e.title} ({e.code})</option>)}</select></label>
    </header>

    {/* Can candidates start? */}
    {readiness ? <StreReadinessPanel r={readiness} subtitle="refreshes every 15 seconds" /> : examId && <p className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-500">{monitor ? "No online candidates for this exam, so there is no start check yet." : <><Spinner className="mr-2" />Checking…</>}</p>}

    <div className="grid gap-5 xl:grid-cols-[1.15fr_.85fr]">
      {/* Key settings */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-base font-semibold text-slate-900">Date, timing and switches</h2>
          <button type="button" className="text-xs font-semibold text-indigo-700 hover:text-indigo-900" onClick={fillTest}>Fill “today, starting now” for a test</button>
        </div>
        {form ? <div className="mt-4 space-y-4">
          {realDates && <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            <span>Test dates in use. Real dates: exam <b>{realDates.exam_date.split("-").reverse().join("/")}</b>, last date <b>{realDates.last_date.split("-").reverse().join("/")}</b>.</span>
            <button type="button" className="font-semibold text-amber-900 underline" onClick={restoreReal}>Restore real dates</button>
          </div>}
          <div className="grid gap-3 sm:grid-cols-2">
            <label className={`block text-sm font-medium text-slate-700 ${errors.exam_date ? "has-error" : ""}`}>Exam date<input type="date" className="input mt-1" value={form.exam_date} onChange={(e) => set("exam_date", e.target.value)} />{err("exam_date")}</label>
            <label className={`block text-sm font-medium text-slate-700 ${errors.last_date ? "has-error" : ""}`}>Last date to register<input type="date" className="input mt-1" value={form.last_date} max={form.exam_date || undefined} onChange={(e) => set("last_date", e.target.value)} />{err("last_date")}</label>
            <label className={`block text-sm font-medium text-slate-700 ${errors.online_duration_minutes ? "has-error" : ""}`}>Exam duration (minutes)<input type="number" min={1} className="input mt-1" value={form.online_duration_minutes} onChange={(e) => set("online_duration_minutes", e.target.value)} />{err("online_duration_minutes")}</label>
            <label className={`block text-sm font-medium text-slate-700 ${errors.online_window_start ? "has-error" : ""}`}>Online window opens (IST)<TimeInput className="mt-1" value={form.online_window_start} onChange={(v) => set("online_window_start", v)} />{err("online_window_start")}</label>
            <label className={`block text-sm font-medium text-slate-700 ${errors.online_window_end ? "has-error" : ""}`}>Online window closes (IST)<TimeInput className="mt-1" value={form.online_window_end} onChange={(v) => set("online_window_end", v)} />{err("online_window_end")}</label>
          </div>
          <p className="rounded-xl bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-600">Candidates can start only on the exam date, between the window open and close times, while “Online exam open” is on. Each candidate then gets the duration above. This one date is used everywhere: website, notices (write {"{exam_date}"} in a notice), admit cards and the exam itself. After a test run, use “Reset attempt” in Online Exam Monitor so the same candidate can test again.</p>
          <div className="grid gap-2">
            {toggle("online_exam_open", "Online exam open", "Signed-in candidates can start the exam inside the window")}
            {toggle("registration_open", "Registration open", "New candidates can register on the website")}
            {toggle("admit_card_open", "Admit card open", "The Admit Card link shows on the website")}
          </div>
          {errors.detail && <p role="alert" className="text-sm text-rose-700">{errors.detail}</p>}
          <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4">
            <button type="button" className="btn-primary inline-flex items-center !px-6" disabled={saving || !dirty} onClick={() => void save()}>{saving ? <><Spinner className="mr-2" />Saving…</> : "Save settings"}</button>
            {dirty && <button type="button" className="btn-ghost" onClick={() => { if (exam) { setForm(toForm(exam)); setErrors({}); } }}>Undo changes</button>}
            {dirty ? <span className="text-xs font-medium text-amber-700">Unsaved changes</span> : <span className="text-xs text-slate-400">All changes saved</span>}
            <Link href="/manage/stre-exams" className="ml-auto text-xs font-semibold text-indigo-700 hover:text-indigo-900">All other settings →</Link>
          </div>
        </div> : <p className="mt-4 text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p>}
      </section>

      {/* Live numbers */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">At a glance</h2>
        <dl className="mt-4 grid grid-cols-2 gap-3">
          {([
            ["Registrations", exam?.registration_count],
            ["Online candidates", counts.total],
            ["Writing now", counts.active],
            ["Connection quiet", counts.disconnected],
            ["Submitted", counts.submitted],
            ["Open issues", counts.issues],
          ] as const).map(([label, value]) => <div key={label} className="rounded-xl bg-slate-50 p-3"><dt className="text-[11px] text-slate-500">{label}</dt><dd className={`mt-1 text-xl font-semibold ${label === "Open issues" && value ? "text-rose-700" : "text-slate-900"}`}>{value ?? "—"}</dd></div>)}
        </dl>
        {exam && <p className="mt-4 text-xs leading-5 text-slate-500">Last date to register: <b className="text-slate-700">{new Date(`${exam.last_date}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</b> · Results {exam.results_published ? <b className="text-emerald-700">published</b> : "not published"}</p>}
      </section>
    </div>

    {/* Every exam section */}
    <section>
      <h2 className="text-base font-semibold text-slate-900">All exam sections</h2>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {SECTIONS.map((s) => <li key={s.href}><Link href={s.href} className="group flex h-full items-start gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-indigo-50 text-indigo-600"><Icon name={s.icon} size={18} /></span>
          <span className="min-w-0"><b className="block text-sm font-semibold text-slate-900 group-hover:text-indigo-700">{s.title}</b><span className="block text-xs leading-5 text-slate-500">{s.text}</span></span>
        </Link></li>)}
      </ul>
    </section>
  </div>;
}
