"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import Modal from "@/components/Modal";
import Spinner from "@/components/Spinner";

type SheetRow = { number: number; id: string; subject: string; section: string; text: string; answered: boolean; selected_letter: string; selected_text: string };
type Sheet = { registration_no: string; name: string; status: string; answered: number; total: number; questions: SheetRow[] };

/** Admin: which questions one candidate attempted and which option they picked. */
export default function StreAnswerSheet({ registrationId, onClose }: { registrationId: string; onClose: () => void }) {
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<"all" | "answered" | "skipped">("all");
  const [focused, setFocused] = useState("");
  const listRef = useRef<HTMLOListElement>(null);

  // Clicking a question number jumps to that question in the list below.
  useEffect(() => {
    if (!focused) return;
    const row = listRef.current?.querySelector<HTMLElement>(`[data-qid="${focused}"]`);
    row?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    const t = window.setTimeout(() => setFocused(""), 1800);
    return () => window.clearTimeout(t);
  }, [focused, filter]);
  const jumpTo = (r: SheetRow) => {
    if ((filter === "answered" && !r.answered) || (filter === "skipped" && r.answered)) setFilter("all");
    setFocused(r.id);
  };

  useEffect(() => {
    let alive = true;
    api<Sheet>(`/stre/admin/online-monitor/${registrationId}/answers/`, { silent: true })
      .then((d) => { if (alive) setSheet(d); })
      .catch((e) => { if (alive) setError(e instanceof ApiError ? e.message : "Could not load the answer sheet."); });
    return () => { alive = false; };
  }, [registrationId]);

  const rows = sheet ? sheet.questions.filter((r) => filter === "all" || (filter === "answered" ? r.answered : !r.answered)) : [];

  return <Modal title={sheet ? `${sheet.name}: attempted questions` : "Attempted questions"} onClose={onClose}>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {!sheet && !error && <p className="py-6 text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p>}
    {sheet && <div className="space-y-4">
      <div className="grid grid-cols-3 gap-2 text-center">
        <div className="rounded-xl bg-emerald-50 p-2.5"><b className="block text-xl text-emerald-800">{sheet.answered}</b><span className="text-[11px] text-emerald-700">Attempted</span></div>
        <div className="rounded-xl bg-slate-100 p-2.5"><b className="block text-xl text-slate-800">{sheet.total - sheet.answered}</b><span className="text-[11px] text-slate-600">Not attempted</span></div>
        <div className="rounded-xl bg-indigo-50 p-2.5"><b className="block text-xl text-indigo-800">{sheet.total}</b><span className="text-[11px] text-indigo-700">Total</span></div>
      </div>
      <div className="flex flex-wrap gap-1.5">{sheet.questions.map((r) => <button type="button" key={r.id} onClick={() => jumpTo(r)} title={r.answered ? `Q${r.number}: option ${r.selected_letter} — show` : `Q${r.number}: not attempted — show`}
        className={`grid h-8 min-w-8 place-items-center rounded-lg px-1 text-[11px] font-semibold transition hover:scale-105 ${r.answered ? "bg-emerald-500 text-white" : "bg-slate-100 text-slate-500 ring-1 ring-slate-200"} ${focused === r.id ? "outline outline-2 outline-offset-2 outline-indigo-600" : ""}`}>{r.number}</button>)}</div>
      <div className="flex gap-1.5 text-xs">{(["all", "answered", "skipped"] as const).map((f) => <button key={f} type="button" onClick={() => setFilter(f)}
        className={`rounded-full px-3 py-1 font-semibold ${filter === f ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600"}`}>{f === "all" ? "All" : f === "answered" ? "Attempted" : "Not attempted"}</button>)}</div>
      {sheet.total === 0 && <p className="text-sm text-slate-500">The candidate has not started the exam yet, so no questions were given.</p>}
      <ol ref={listRef} className="max-h-[50vh] space-y-2 overflow-y-auto pr-1">{rows.map((r) => <li key={r.id} data-qid={r.id} className={`scroll-my-2 rounded-xl border p-3 text-sm transition ${focused === r.id ? "border-indigo-500 ring-2 ring-indigo-300" : r.answered ? "border-emerald-200" : "border-slate-200"} ${r.answered ? "bg-emerald-50/50" : ""}`}>
        <div className="flex items-start justify-between gap-3">
          <p className="min-w-0 text-slate-800"><b className="mr-1">Q{r.number}.</b>{r.text}</p>
          <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${r.answered ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-600"}`}>{r.answered ? `Option ${r.selected_letter}` : "Not attempted"}</span>
        </div>
        {r.answered && <p className="mt-1.5 text-xs text-emerald-900">Picked: {r.selected_text}</p>}
        {(r.subject || r.section) && <p className="mt-1 text-[11px] text-slate-500">{[r.subject, r.section].filter(Boolean).join(" · ")}</p>}
      </li>)}</ol>
    </div>}
  </Modal>;
}
