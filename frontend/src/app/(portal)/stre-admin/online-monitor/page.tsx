"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreReadinessPanel, { type Readiness } from "@/components/StreReadinessPanel";
import StreAnswerSheet from "@/components/StreAnswerSheet";
import type { Row } from "@/lib/types";

const WARNING_LABEL: Record<string, string> = { no_face: "face not visible", multiple_faces: "more than one face", tab_switch: "left the exam window", fullscreen_exit: "left full screen", camera_off: "camera stopped" };

type MonitorRow = Row & {
  id: string; exam_id: string; registration_no: string; roll_no: string; name: string; mobile: string; email: string;
  school_name: string; class_level: string; slot: string; registration_status: string;
  exam_state: "not_entered" | "opened" | "system_check" | "active" | "disconnected" | "expired" | "submitted";
  session_status: string; opened_at: string | null; system_check_at: string | null; started_at: string | null;
  last_seen_at: string | null; submitted_at: string | null; answered: number; total_questions: number;
  issue_note: string; issue_reported_at: string | null;
  warning_count?: number; last_warning?: string; auto_submit_reason?: string;
};
type MonitorData = { counts: Record<string, number>; results: MonitorRow[]; readiness?: Readiness[] };

const STATE: Record<MonitorRow["exam_state"], { label: string; tone: string }> = {
  not_entered: { label: "Not entered", tone: "slate" },
  opened: { label: "Exam page opened", tone: "indigo" },
  system_check: { label: "System check done", tone: "blue" },
  active: { label: "Active now", tone: "green" },
  disconnected: { label: "Connection quiet", tone: "amber" },
  expired: { label: "Time ended · submit pending", tone: "red" },
  submitted: { label: "Submitted", tone: "purple" },
};
const when = (value: string | null) => value ? new Date(value).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "—";

export default function StreOnlineMonitorPage() {
  const [exams, setExams] = useState<Row[]>([]);
  const [exam, setExam] = useState("");
  const [data, setData] = useState<MonitorData | null>(null);
  const [busy, setBusy] = useState("");
  const [loading, setLoading] = useState(false);
  const [sheetFor, setSheetFor] = useState("");

  useEffect(() => {
    api<{ results: Row[] }>("/stre/admin/exams/?page_size=200").then((result) => {
      setExams(result.results);
      if (result.results[0]) setExam(String(result.results[0].id));
    }).catch(() => toast.error("Could not load exams."));
  }, []);

  const load = useCallback(async (quiet = false) => {
    if (!exam) return;
    if (!quiet) setLoading(true);
    try { setData(await api<MonitorData>(`/stre/admin/online-monitor/?exam=${encodeURIComponent(exam)}`)); }
    catch (error) { if (!quiet) toast.error(error instanceof ApiError ? error.message : "Could not load online exam activity."); }
    finally { if (!quiet) setLoading(false); }
  }, [exam]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const timer = window.setInterval(() => { if (document.visibilityState === "visible" && !busy) void load(true); }, 15_000);
    return () => window.clearInterval(timer);
  }, [load, busy]);

  const resolve = async (row: MonitorRow) => {
    setBusy(row.id);
    try { await api(`/stre/admin/online-monitor/${row.id}/resolve/`, { method: "POST" }); toast.success(`Issue for ${row.name} marked resolved.`); await load(true); }
    catch { /* api() shows the request error */ }
    finally { setBusy(""); }
  };

  const remove = async (row: MonitorRow) => {
    const paidWarning = row.registration_status === "paid" || row.registration_status === "admit_card_issued" ? "\n\nThis candidate has PAID the fee. Any refund must be handled separately." : "";
    const typed = window.prompt(`Delete ${row.name} (${row.registration_no}) permanently? This removes the registration, exam answers and proctoring snapshots. It cannot be undone.${paidWarning}\n\nType DELETE to confirm:`);
    if (typed === null) return;
    if (typed.trim().toUpperCase() !== "DELETE") { toast.error("Not deleted — you must type DELETE."); return; }
    setBusy(row.id);
    try { await api(`/stre/admin/registrations/${row.id}/`, { method: "DELETE" }); toast.success(`${row.name} (${row.registration_no}) deleted.`); await load(true); }
    catch { /* api() shows the request error */ }
    finally { setBusy(""); }
  };

  const addTime = async (row: MonitorRow) => {
    const raw = window.prompt(`Extra minutes for ${row.name} (1 to 60).\n\nUse it when the candidate lost power or internet. The current section and the total time both move.`, "10");
    if (raw === null) return;
    const minutes = Number(raw);
    if (!Number.isInteger(minutes) || minutes < 1 || minutes > 60) { toast.error("Enter a whole number of minutes between 1 and 60."); return; }
    setBusy(row.id);
    try { const r = await api<{ detail: string }>(`/stre/admin/online-monitor/${row.id}/extend/`, { method: "POST", body: { minutes } }); toast.success(r.detail); await load(true); }
    catch { /* api() shows the request error */ }
    finally { setBusy(""); }
  };

  const resetAttempt = async (row: MonitorRow) => {
    if (!window.confirm(`Clear ${row.name}'s exam attempt so they can take the exam again?\n\nThis removes their answers, camera photos, result and feedback for this exam. Their registration stays. Use it for test runs.`)) return;
    setBusy(row.id);
    try { await api(`/stre/admin/online-monitor/${row.id}/reset/`, { method: "POST" }); toast.success(`${row.name} can take the exam again.`); await load(true); }
    catch { /* api() shows the request error */ }
    finally { setBusy(""); }
  };

  const counts = data?.counts ?? {};
  const cards = [["Online applications", counts.total], ["Not entered", counts.not_entered], ["Page opened", counts.opened], ["System check", counts.system_check], ["In exam", counts.in_progress], ["Active now", counts.active], ["Connection quiet", counts.disconnected], ["Time ended", counts.expired], ["Submitted", counts.submitted], ["Open issues", counts.issues]];
  const rows = [...(data?.results ?? [])].sort((a, b) => Number(!!b.issue_note) - Number(!!a.issue_note) || a.registration_no.localeCompare(b.registration_no));

  return <div className="space-y-5">
    <header className="portal-admin-heading flex flex-wrap items-end gap-3">
      <div className="mr-auto"><p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">STRE exam operations</p><h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Online exam monitor</h1><p className="mt-1.5 text-sm text-slate-500">See who entered, completed the system check, is active, disconnected, or needs help. Activity refreshes every 15 seconds.</p></div>
      <label className="text-xs font-medium text-slate-600">Exam<select className="input mt-1.5 min-w-56" value={exam} onChange={(event) => setExam(event.target.value)}><option value="">Select exam</option>{exams.map((item) => <option key={String(item.id)} value={String(item.id)}>{String(item.title)} ({String(item.code)})</option>)}</select></label>
      <button className="btn-ghost" disabled={loading || !!busy} onClick={() => void load()}>{loading ? <Spinner /> : "Refresh now"}</button>
    </header>

    {data?.readiness?.map((r) => <StreReadinessPanel key={r.exam_id} r={r} subtitle={`${r.title} (${r.code})`} action={<Link href="/manage/stre-exams" className="btn-ghost !py-2 text-xs">Fix in Exams &amp; Fees</Link>} />)}

    <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">{cards.map(([label, value]) => <div key={String(label)} className="rounded-2xl border border-slate-200/80 bg-white p-3 shadow-sm"><span className="block text-[11px] text-slate-500">{label}</span><span className="mt-1 block text-xl font-semibold text-slate-900">{value ?? "—"}</span></div>)}</section>
    <p className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-950">“Connection quiet” means no exam page heartbeat was received for 90 seconds. Ask the candidate to reopen the same exam link; saved answers and the server timer remain in place. Candidate issue reports appear at the top of the list.</p>

    <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white shadow-sm">
      <table className="w-full min-w-[1060px] text-left text-sm"><thead className="border-b border-slate-100 bg-slate-50/80 text-[10px] uppercase tracking-[0.12em] text-slate-500"><tr><th className="px-4 py-3">Candidate</th><th className="px-4 py-3">Exam status</th><th className="px-4 py-3">Progress</th><th className="px-4 py-3">Last activity</th><th className="px-4 py-3">Candidate issue</th><th className="px-4 py-3 text-right">Contact / action</th></tr></thead>
        <tbody className="divide-y divide-slate-100">{loading && !data && <tr><td colSpan={6} className="px-4 py-7 text-slate-500"><Spinner className="mr-2" />Loading online candidates…</td></tr>}{!loading && rows.length === 0 && <tr><td colSpan={6} className="px-4 py-10 text-center text-slate-500">No online registrations for this exam.</td></tr>}{rows.map((row) => {
          const info = STATE[row.exam_state];
          const stamp = row.submitted_at || row.last_seen_at || row.started_at || row.system_check_at || row.opened_at;
          return <tr key={row.id} className={row.issue_note ? "bg-amber-50/60" : "hover:bg-indigo-50/30"}>
            <td className="px-4 py-3"><b className="block font-medium text-slate-900">{row.name}</b><span className="text-xs text-slate-500">{row.registration_no} · Roll {row.roll_no || "not assigned"}</span><span className="block text-xs text-slate-500">{row.school_name || "School not listed"} · Class {row.class_level || "—"} · {row.slot || "Default slot"}</span></td>
            <td className="px-4 py-3"><span className={`status-pill status-pill--${info.tone === "indigo" || info.tone === "blue" ? "slate" : info.tone === "purple" ? "green" : info.tone === "red" ? "red" : info.tone}`}>{info.label}</span>{row.started_at && <span className="mt-1 block text-[11px] text-slate-500">Started {when(row.started_at)}</span>}</td>
            <td className="px-4 py-3"><span className="font-semibold text-slate-800">{row.answered}/{row.total_questions}</span><span className="block text-[11px] text-slate-500">attempted</span>{(row.warning_count ?? 0) > 0 && <span className={`mt-1 inline-block rounded-full px-2 py-0.5 text-[11px] font-semibold ${row.auto_submit_reason ? "bg-red-600 text-white" : "bg-red-100 text-red-700"}`} title={row.auto_submit_reason || `Last: ${WARNING_LABEL[row.last_warning ?? ""] ?? row.last_warning}`}>{row.warning_count} warning{row.warning_count === 1 ? "" : "s"}{row.auto_submit_reason ? " · auto-submitted" : ""}</span>}{row.session_status && row.session_status !== "not_started" && <button type="button" onClick={() => setSheetFor(row.id)} className="mt-1 text-[11px] font-semibold text-indigo-700 hover:underline">See which questions</button>}</td>
            <td className="px-4 py-3 text-xs text-slate-600">{when(stamp)}{row.system_check_at && <span className="mt-1 block">Check passed {when(row.system_check_at)}</span>}</td>
            <td className="max-w-xs px-4 py-3 text-xs">{row.issue_note ? <><b className="text-amber-900">Needs help</b><p className="mt-1 whitespace-pre-wrap text-slate-700">{row.issue_note}</p><span className="mt-1 block text-[11px] text-slate-500">{when(row.issue_reported_at)}</span></> : <span className="text-slate-400">No open issue</span>}</td>
            <td className="px-4 py-3"><div className="flex flex-wrap justify-end gap-1.5"><a className="resource-action-btn" href={`tel:${row.mobile}`}><Icon name="phone" size={13} className="mr-1" />Call</a><a className="resource-action-btn" href={`mailto:${row.email}`}><Icon name="mail" size={13} className="mr-1" />Email</a>{row.session_status === "in_progress" && <button className="resource-action-btn resource-action-btn--primary" disabled={!!busy} onClick={() => void addTime(row)} title="Give extra minutes after a power cut or internet loss">{busy === row.id ? <Spinner /> : <><Icon name="clock" size={13} className="mr-1" />Add time</>}</button>}{row.session_status && <button className="resource-action-btn" disabled={!!busy} onClick={() => void resetAttempt(row)} title="Clear the attempt so the candidate can take the exam again">{busy === row.id ? <Spinner /> : "Reset attempt"}</button>}{row.issue_note && <button className="resource-action-btn resource-action-btn--primary" disabled={!!busy} onClick={() => void resolve(row)}>{busy === row.id ? <Spinner /> : "Resolve issue"}</button>}<button className="resource-action-btn resource-action-btn--danger" disabled={!!busy} onClick={() => void remove(row)}>{busy === row.id ? <Spinner /> : <><Icon name="trash" size={13} className="mr-1" />Delete</>}</button></div></td>
          </tr>;
        })}</tbody>
      </table>
    </div>
    {sheetFor && <StreAnswerSheet registrationId={sheetFor} onClose={() => setSheetFor("")} />}
  </div>;
}
