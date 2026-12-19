"use client";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/lib/toast";
import type { Paginated, Row } from "@/lib/types";
import Icon from "@/components/Icon";
import Modal from "@/components/Modal";
import Spinner from "@/components/Spinner";

type Option = { id?: string; text: string; is_correct: boolean; order: number };
type Question = Row & { id: string; text: string; marks: string | number; order: number; is_active: boolean; options: Option[] };

function emptyOptions(): Option[] {
  return [
    { text: "", is_correct: true, order: 0 },
    { text: "", is_correct: false, order: 1 },
    { text: "", is_correct: false, order: 2 },
    { text: "", is_correct: false, order: 3 },
  ];
}

function QuestionForm({
  initial, onSave, onCancel, busy,
}: { initial?: Question; onSave: (data: { text: string; marks: string; order: string; is_active: boolean; options: Option[] }) => void; onCancel: () => void; busy: boolean }) {
  const [text, setText] = useState(initial?.text ?? "");
  const [marks, setMarks] = useState(String(initial?.marks ?? "1"));
  const [order, setOrder] = useState(String(initial?.order ?? "0"));
  const [isActive, setIsActive] = useState(initial?.is_active ?? true);
  const [options, setOptions] = useState<Option[]>(initial?.options?.length ? initial.options.map((o, i) => ({ ...o, order: i })) : emptyOptions());
  const [error, setError] = useState("");

  const setOptionText = (i: number, value: string) => setOptions((prev) => prev.map((o, idx) => (idx === i ? { ...o, text: value } : o)));
  const setCorrect = (i: number) => setOptions((prev) => prev.map((o, idx) => ({ ...o, is_correct: idx === i })));
  const addOption = () => setOptions((prev) => [...prev, { text: "", is_correct: false, order: prev.length }]);
  const removeOption = (i: number) => setOptions((prev) => prev.filter((_, idx) => idx !== i).map((o, idx) => ({ ...o, order: idx })));

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const cleanOptions = options.map((o, i) => ({ ...o, text: o.text.trim(), order: i }));
    if (!text.trim()) return setError("Enter the question text.");
    if (cleanOptions.filter((o) => o.text).length < 2) return setError("Add at least 2 options.");
    if (cleanOptions.some((o) => o.is_correct && !o.text)) return setError("The correct option cannot be blank.");
    if (cleanOptions.filter((o) => o.is_correct).length !== 1) return setError("Mark exactly one option as correct.");
    setError("");
    onSave({ text: text.trim(), marks, order, is_active: isActive, options: cleanOptions.filter((o) => o.text) });
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
      <label className="block text-xs font-semibold text-slate-800">Question text<span className="text-red-500"> *</span>
        <textarea className="input mt-1.5" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="block text-xs font-semibold text-slate-800">Marks
          <input className="input mt-1.5" type="number" step="0.5" min="0" value={marks} onChange={(e) => setMarks(e.target.value)} />
        </label>
        <label className="block text-xs font-semibold text-slate-800">Order (lower shows first)
          <input className="input mt-1.5" type="number" value={order} onChange={(e) => setOrder(e.target.value)} />
        </label>
      </div>
      <div className="space-y-2">
        <p className="text-xs font-semibold text-slate-800">Options — pick the correct one<span className="text-red-500"> *</span></p>
        {options.map((o, i) => (
          <div key={i} className="flex items-center gap-2">
            <input type="radio" name="correct-option" checked={o.is_correct} onChange={() => setCorrect(i)} aria-label={`Option ${i + 1} is correct`} className="h-4 w-4 shrink-0 accent-indigo-600" />
            <input className="input flex-1" placeholder={`Option ${i + 1}`} value={o.text} onChange={(e) => setOptionText(i, e.target.value)} />
            {options.length > 2 && <button type="button" onClick={() => removeOption(i)} className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600" aria-label="Remove option"><Icon name="trash" size={15} /></button>}
          </div>
        ))}
        <button type="button" onClick={addOption} className="btn-ghost !py-1.5 text-xs"><Icon name="plus" size={14} className="mr-1" />Add option</button>
      </div>
      <label className="flex items-center gap-2 text-xs font-semibold text-slate-800">
        <input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} className="h-4 w-4 accent-indigo-600" />
        Active (shown to candidates)
      </label>
      <div className="flex justify-end gap-2 pt-2">
        <button type="button" onClick={onCancel} className="btn-ghost">Cancel</button>
        <button type="submit" disabled={busy} className="btn-primary">{busy ? <Spinner /> : "Save"}</button>
      </div>
    </form>
  );
}

export default function StreQuestionsPage() {
  const [exams, setExams] = useState<Row[]>([]);
  const [exam, setExam] = useState("");
  const [data, setData] = useState<Paginated<Question> | null>(null);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Question | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<Paginated<Row>>("/stre/admin/exams/?page_size=200").then((d) => { setExams(d.results); if (d.results[0]) setExam(d.results[0].id); }).catch(() => {});
  }, []);

  const load = useCallback(async () => {
    if (!exam) return;
    setData(null);
    try {
      setData(await api<Paginated<Question>>(`/stre/admin/questions/?exam=${exam}&page_size=200`));
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not load questions.");
      setData({ count: 0, next: null, previous: null, results: [] });
    }
  }, [exam]);
  useEffect(() => { void load(); }, [load]);

  const save = async (payload: { text: string; marks: string; order: string; is_active: boolean; options: Option[] }) => {
    setBusy(true);
    try {
      if (editing) {
        await api(`/stre/admin/questions/${editing.id}/`, { method: "PATCH", body: payload });
        toast.success("Question updated.");
      } else {
        await api("/stre/admin/questions/", { method: "POST", body: { exam_id: exam, ...payload } });
        toast.success("Question added.");
      }
      setAdding(false);
      setEditing(null);
      await load();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not save the question.");
    } finally {
      setBusy(false);
    }
  };

  const remove = async (q: Question) => {
    if (!window.confirm(`Delete this question? "${q.text.slice(0, 60)}"`)) return;
    try {
      await api(`/stre/admin/questions/${q.id}/`, { method: "DELETE" });
      toast.success("Question deleted.");
      await load();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not delete the question.");
    }
  };

  const totalMarks = data?.results.reduce((sum, q) => sum + Number(q.marks || 0), 0) ?? 0;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">STRE admin</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Online Exam Question Bank</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">MCQ questions for the online exam. Candidates see them shuffled, with options shuffled too.</p>
        </div>
        <button type="button" onClick={() => setAdding(true)} disabled={!exam} className="btn-primary"><Icon name="plus" size={16} className="mr-2" />Add question</button>
      </div>

      {exams.length === 0 && <p className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">No exam has been created yet. Go to <b>Exams & Fees</b> to create the exam, set the fee and open registration.</p>}

      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
        <label className="text-xs font-medium text-slate-600">Exam
          <select className="input mt-1.5" value={exam} onChange={(e) => setExam(e.target.value)}>
            {exams.map((e) => <option key={e.id} value={e.id}>{e.title} ({e.code})</option>)}
          </select>
        </label>
        {data && <p className="text-sm text-slate-500">{data.results.length} question{data.results.length === 1 ? "" : "s"} — {totalMarks} total marks</p>}
      </div>

      {!data ? (
        <p className="py-10 text-center text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p>
      ) : data.results.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-300 bg-white py-10 text-center text-sm text-slate-500">No questions yet for this exam. Add one to enable the online exam.</p>
      ) : (
        <div className="space-y-3">
          {data.results.map((q, i) => (
            <div key={q.id} className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-slate-900">{i + 1}. {q.text}</p>
                  <p className="mt-1 text-xs text-slate-500">{q.marks} mark{Number(q.marks) === 1 ? "" : "s"} {!q.is_active && <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 font-semibold text-slate-500">Inactive</span>}</p>
                  <ul className="mt-2 space-y-1">
                    {q.options.map((o) => (
                      <li key={o.id} className={`text-xs ${o.is_correct ? "font-semibold text-emerald-700" : "text-slate-600"}`}>{o.is_correct ? "✓ " : "• "}{o.text}</li>
                    ))}
                  </ul>
                </div>
                <div className="flex shrink-0 gap-1">
                  <button type="button" onClick={() => setEditing(q)} className="rounded-lg p-2 text-slate-400 hover:bg-indigo-50 hover:text-indigo-600" aria-label="Edit"><Icon name="pencil" size={15} /></button>
                  <button type="button" onClick={() => void remove(q)} className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600" aria-label="Delete"><Icon name="trash" size={15} /></button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {(adding || editing) && (
        <Modal title={editing ? "Edit question" : "Add question"} onClose={() => { setAdding(false); setEditing(null); }}>
          <QuestionForm key={editing?.id ?? "new"} initial={editing ?? undefined} busy={busy} onCancel={() => { setAdding(false); setEditing(null); }} onSave={save} />
        </Modal>
      )}
    </div>
  );
}
