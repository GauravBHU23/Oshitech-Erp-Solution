"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import { toast } from "@/lib/toast";
import type { Row } from "@/lib/types";

type AttendanceRow = Row & {
  id: string; exam_id: string; exam: string; registration_no: string; roll_no: string; name: string;
  school_name: string; class_level: string; subject: string; exam_mode: "online" | "offline"; slot: string;
  registration_status: string; attendance: "present" | "absent" | "pending"; attendance_source: string;
  marked_at: string | null; session_status: string;
};
type Sheet = { counts: Record<string, number>; results: AttendanceRow[] };

export default function StreAttendancePage() {
  const [exams, setExams] = useState<Row[]>([]);
  const [exam, setExam] = useState("");
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [busy, setBusy] = useState("");

  useEffect(() => {
    api<{ results: Row[] }>("/stre/admin/exams/?page_size=200").then((d) => {
      setExams(d.results); if (d.results[0]) setExam(String(d.results[0].id));
    }).catch(() => toast.error("Could not load exams."));
  }, []);

  const load = useCallback(async () => {
    if (!exam) return;
    setSheet(null);
    try { setSheet(await api<Sheet>(`/stre/admin/registrations/attendance/?exam=${encodeURIComponent(exam)}`)); }
    catch { toast.error("Could not load the attendance sheet."); }
  }, [exam]);
  useEffect(() => { void load(); }, [load]);

  const mark = async (row: AttendanceRow, status: "present" | "absent") => {
    setBusy(row.id);
    try { await api(`/stre/admin/registrations/${row.id}/attendance/`, { method: "POST", body: { status } }); toast.success(`${row.name}: marked ${status}.`); await load(); }
    catch { /* api() shows a useful error */ }
    finally { setBusy(""); }
  };

  const clearMark = async (row: AttendanceRow) => {
    const online = row.exam_mode === "online";
    if (!window.confirm(online
      ? `Reset the online exam of ${row.name}? This deletes their exam session, saved answers and proctoring snapshots. They go back to Not marked and can start the exam again.`
      : `Clear the ${row.attendance} mark of ${row.name}? They go back to Not marked.`)) return;
    setBusy(row.id);
    try { await api(`/stre/admin/registrations/${row.id}/attendance/`, { method: "DELETE" }); toast.success(`${row.name}: attendance mark cleared.`); await load(); }
    catch { /* api() shows a useful error */ }
    finally { setBusy(""); }
  };

  const download = () => {
    if (!sheet) return;
    const headers = ["Registration no", "Roll no", "Candidate", "School", "Class", "Subject", "Mode", "Slot", "Registration status", "Attendance", "Marked at", "Online session"];
    const values = sheet.results.map((r) => [r.registration_no, r.roll_no, r.name, r.school_name, r.class_level, r.subject, r.exam_mode, r.slot, r.registration_status, r.attendance, r.marked_at ? new Date(r.marked_at).toLocaleString("en-IN") : "", r.session_status]);
    const csv = [headers, ...values].map((line) => line.map((v) => `"${String(v ?? "").replaceAll('"', '""')}"`).join(",")).join("\r\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a"); a.href = url; a.download = "stre-exam-attendance.csv"; a.click(); URL.revokeObjectURL(url);
  };

  const downloadPdf = async (mode: "all" | "offline") => {
    if (!exam) return;
    setBusy("pdf");
    try {
      const response = await fetch(`/api/v1/stre/admin/registrations/attendance/pdf/?exam=${encodeURIComponent(exam)}&mode=${mode}`, { credentials: "include", cache: "no-store" });
      if (!response.ok) throw new Error("Could not create the attendance PDF.");
      const url = URL.createObjectURL(await response.blob());
      const a = document.createElement("a"); a.href = url; a.download = `stre-${mode}-attendance.pdf`; a.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      toast.success(`${mode === "offline" ? "Offline attendance" : "Full attendance"} PDF downloaded.`);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not download the PDF.");
    } finally { setBusy(""); }
  };

  const counts = sheet?.counts ?? {};
  const cards = [["All applications", counts.total], ["Eligible to sit", counts.eligible], ["Online forms", counts.online], ["Offline forms", counts.offline], ["Paid", counts.paid], ["Present", counts.present], ["Absent", counts.absent], ["Not marked", counts.pending]];
  return <div className="space-y-5">
    <header className="portal-admin-heading flex flex-wrap items-end gap-3">
      <div className="mr-auto"><p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">STRE exam operations</p><h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Exam attendance</h1><p className="mt-1.5 text-sm text-slate-500">Every submitted application appears here. Online presence is recorded when the candidate starts the exam.</p></div>
      <label className="text-xs font-medium text-slate-600">Exam<select className="input mt-1.5 min-w-56" value={exam} onChange={(e) => setExam(e.target.value)}><option value="">Select exam</option>{exams.map((x) => <option key={String(x.id)} value={String(x.id)}>{String(x.title)} ({String(x.code)})</option>)}</select></label>
      <button className="btn-ghost" disabled={!sheet} onClick={download}><Icon name="download" size={15} className="mr-2" />Export sheet</button>
      <button className="btn-ghost" disabled={!sheet || !!busy} onClick={() => void downloadPdf("offline")}>{busy === "pdf" ? <Spinner /> : <><Icon name="download" size={15} className="mr-2" />Offline PDF</>}</button>
      <button className="btn-primary" disabled={!sheet || !!busy} onClick={() => void downloadPdf("all")}>{busy === "pdf" ? <Spinner /> : <><Icon name="download" size={15} className="mr-2" />Full sheet PDF</>}</button>
      <button className="btn-ghost" disabled={!!busy} onClick={() => void load()}>Refresh</button>
    </header>

    <section className="grid grid-cols-2 gap-3 sm:grid-cols-4 2xl:grid-cols-8">{cards.map(([label, value]) => <div key={String(label)} className="rounded-2xl border border-slate-200/80 bg-white p-3 shadow-sm"><span className="block text-[11px] text-slate-500">{label}</span><span className="mt-1 block text-xl font-semibold text-slate-900">{value ?? "—"}</span></div>)}</section>
    <p className="rounded-xl border border-indigo-100 bg-indigo-50/70 px-4 py-3 text-sm text-indigo-950"><b>Online:</b> present is added automatically when an exam session begins. <b>Offline:</b> use Present or Absent after checking the candidate at the venue. New applications stay Not marked until exam-day attendance is recorded.</p>
    <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white shadow-sm">
      <table className="w-full min-w-[980px] text-left text-sm"><thead className="border-b border-slate-100 bg-slate-50/80 text-[10px] uppercase tracking-[0.12em] text-slate-500"><tr><th className="px-4 py-3">Candidate</th><th className="px-4 py-3">Reg. / Roll no.</th><th className="px-4 py-3">Mode / Slot</th><th className="px-4 py-3">Application</th><th className="px-4 py-3">Attendance</th><th className="px-4 py-3">Exam session</th><th className="px-4 py-3 text-right">Mark offline attendance</th></tr></thead>
        <tbody className="divide-y divide-slate-100">{!sheet && <tr><td colSpan={7} className="px-4 py-7 text-slate-500"><Spinner className="mr-2" />Loading attendance…</td></tr>}{sheet?.results.length === 0 && <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-500">No applications for this exam yet.</td></tr>}{sheet?.results.map((r) => <tr key={r.id} className="hover:bg-indigo-50/30"><td className="px-4 py-3"><b className="block font-medium text-slate-800">{r.name}</b><span className="text-xs text-slate-500">{r.school_name || "School not listed"} · {r.class_level || "—"} · {r.subject}</span></td><td className="px-4 py-3 font-mono text-xs">{r.registration_no}<span className="block text-indigo-600">{r.roll_no || "—"}</span></td><td className="px-4 py-3"><span className="capitalize">{r.exam_mode}</span><span className="block text-xs text-slate-500">{r.slot || "Default slot"}</span></td><td className="px-4 py-3 text-xs">{r.registration_status.replaceAll("_", " ")}</td><td className="px-4 py-3"><span className={`status-pill status-pill--${r.attendance === "present" ? "green" : r.attendance === "absent" ? "red" : "slate"}`}>{r.attendance}</span>{r.marked_at && <span className="mt-1 block text-[11px] text-slate-500">{new Date(r.marked_at).toLocaleString("en-IN")}</span>}</td><td className="px-4 py-3 text-xs">{r.session_status.replaceAll("_", " ")}</td><td className="px-4 py-3"><div className="flex justify-end gap-1.5">{busy === r.id ? <Spinner /> : <><button className="resource-action-btn resource-action-btn--primary" disabled={r.exam_mode === "online"} title={r.exam_mode === "online" ? "Online presence is recorded automatically" : "Mark candidate present"} onClick={() => void mark(r, "present")}>Present</button><button className="resource-action-btn" disabled={r.exam_mode === "online"} title={r.exam_mode === "online" ? "Online status is based on exam session start" : "Mark candidate absent"} onClick={() => void mark(r, "absent")}>Absent</button>{(() => { const clearable = r.attendance_source === "admin" || (r.exam_mode === "online" && r.session_status !== "not_started"); return <button className="resource-action-btn resource-action-btn--danger" disabled={!clearable} title={!clearable ? "Nothing to clear yet" : r.exam_mode === "online" ? "Reset this candidate's online exam" : "Remove this manual mark"} onClick={() => void clearMark(r)}><Icon name="trash" size={13} /></button>; })()}</>}</div></td></tr>)}</tbody>
      </table>
    </div>
  </div>;
}
