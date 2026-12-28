"use client";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/lib/toast";
import type { Paginated, Row } from "@/lib/types";
import Icon from "@/components/Icon";
import Modal from "@/components/Modal";
import Spinner from "@/components/Spinner";

const BANDS = [["3-5", "Classes 3–5"], ["6-8", "Classes 6–8"], ["9-12", "Classes 9–12"], ["higher", "Graduation / PG"], ["all", "All classes"]] as const;

type Option = { id?: string; text: string; is_correct: boolean; order: number };
type Question = Row & { id: string; subject: string; class_band: string; section: string; text: string; marks: string | number; order: number; is_active: boolean; options: Option[] };
type QuestionPayload = { subject: string; class_band: string; section: string; text: string; marks: string; order: string; is_active: boolean; options: Option[] };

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
}: { initial?: Question; onSave: (data: QuestionPayload) => void; onCancel: () => void; busy: boolean }) {
  const [subject, setSubject] = useState(initial?.subject ?? "");
  const [classBand, setClassBand] = useState(initial?.class_band ?? "all");
  const [section, setSection] = useState(initial?.section ?? "General");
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
    onSave({ subject: subject.trim(), class_band: classBand, section: section.trim() || "General", text: text.trim(), marks, order, is_active: isActive, options: cleanOptions.filter((o) => o.text) });
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
      <label className="block text-xs font-semibold text-slate-800">Question text<span className="text-red-500"> *</span>
        <textarea className="input mt-1.5" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="block text-xs font-semibold text-slate-800">Subject (blank = all candidates)
          <input className="input mt-1.5" maxLength={100} placeholder="e.g. Mathematics" value={subject} onChange={(e) => setSubject(e.target.value)} />
        </label>
        <label className="block text-xs font-semibold text-slate-800">Class band
          <select className="input mt-1.5" value={classBand} onChange={(e) => setClassBand(e.target.value)}><option value="all">All classes</option><option value="3-5">Classes 3–5</option><option value="6-8">Classes 6–8</option><option value="9-12">Classes 9–12</option><option value="higher">Graduation / post-graduation</option></select>
        </label>
        <label className="block text-xs font-semibold text-slate-800">Section
          <input className="input mt-1.5" maxLength={100} placeholder="e.g. Algebra" value={section} onChange={(e) => setSection(e.target.value)} />
        </label>
      </div>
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
  const [importing, setImporting] = useState(false);
  const [importBusy, setImportBusy] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importSection, setImportSection] = useState("");
  const [importBand, setImportBand] = useState("");
  const [importCheck, setImportCheck] = useState<{ total: number; valid: number; invalid: number; errors: string[]; preview: { question: string; subject?: string; class_band?: string; section?: string }[] } | null>(null);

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

  const save = async (payload: QuestionPayload) => {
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

  const runImport = async (dryRun: boolean) => {
    if (!exam || !importFile) return;
    setImportBusy(true);
    try {
      const form = new FormData();
      form.set("exam", exam); form.set("file", importFile); form.set("dry_run", String(dryRun));
      form.set("section", importSection); form.set("class_band", importBand);
      const result = await api<{ total: number; valid: number; invalid: number; errors: string[]; preview: { question: string; subject?: string; class_band?: string; section?: string }[]; imported?: number }>("/stre/admin/questions/import/", { method: "POST", body: form });
      if (dryRun) setImportCheck(result);
      else { toast.success(`${result.imported ?? 0} questions imported.`); setImporting(false); setImportFile(null); setImportCheck(null); await load(); }
    } catch (e) { toast.error(e instanceof ApiError ? e.message : "Could not import questions."); }
    finally { setImportBusy(false); }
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

  const bandSummary = Object.entries((data?.results ?? []).reduce<Record<string, { count: number; marks: number }>>((summary, question) => {
    const band = question.class_band || "all";
    const current = summary[band] ?? { count: 0, marks: 0 };
    summary[band] = { count: current.count + 1, marks: current.marks + Number(question.marks || 0) };
    return summary;
  }, {}));

  const examRow = exams.find((e) => e.id === exam) as (Row & { section_time_limits?: Record<string, number> }) | undefined;
  const sectionNames = Array.from(new Set([
    ...Object.keys(examRow?.section_time_limits ?? {}),
    ...(data?.results ?? []).map((q) => q.section || "General"),
  ])).sort();
  const sectionCount = (name: string, band?: string) => (data?.results ?? []).filter((q) => (q.section || "General") === name && (!band || q.class_band === band)).length;
  const openImport = (section = "", band = "") => { setImportSection(section); setImportBand(band); setImportFile(null); setImportCheck(null); setImporting(true); };
  const closeImport = () => { setImporting(false); setImportCheck(null); setImportFile(null); };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">STRE admin</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Online Exam Question Bank</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">MCQ questions for the online exam. Candidates see them shuffled, with options shuffled too.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => openImport()} disabled={!exam} className="btn-ghost"><Icon name="upload" size={16} className="mr-2" />Bulk upload</button>
          <button type="button" onClick={() => setAdding(true)} disabled={!exam} className="btn-primary"><Icon name="plus" size={16} className="mr-2" />Add question</button>
        </div>
      </div>

      {exams.length === 0 && <p className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">No exam has been created yet. Go to <b>Exams & Fees</b> to create the exam, set the fee and open registration.</p>}

      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
        <label className="text-xs font-medium text-slate-600">Exam
          <select className="input mt-1.5" value={exam} onChange={(e) => setExam(e.target.value)}>
            {exams.map((e) => <option key={e.id} value={e.id}>{e.title} ({e.code})</option>)}
          </select>
        </label>
        {data && <div className="flex flex-wrap gap-2 text-xs text-slate-600">{bandSummary.map(([band, summary]) => <span key={band} className="rounded-full bg-slate-100 px-3 py-1.5">{band === "all" ? "All classes" : band === "higher" ? "Graduation / PG" : `Classes ${band}`} · {summary.count} questions · {summary.marks} marks</span>)}</div>}
      </div>

      {data && sectionNames.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {sectionNames.map((name) => (
            <div key={name} className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
              <div>
                <p className="text-sm font-semibold text-slate-900">{name}</p>
                <p className="mt-1 text-xs text-slate-500">{sectionCount(name)} questions{BANDS.map(([b, label]) => sectionCount(name, b) ? ` · ${label} ${sectionCount(name, b)}` : "").join("")}</p>
              </div>
              <button type="button" onClick={() => openImport(name)} className="btn-ghost w-full !py-2 text-xs"><Icon name="upload" size={14} className="mr-1.5" />Upload to this section</button>
            </div>
          ))}
        </div>
      )}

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
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-indigo-600">{q.subject || "All subjects"} · {q.class_band || "All classes"} · {q.section || "General"}</p>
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
      {importing && (
        <Modal title={importSection ? `Bulk upload: ${importSection}` : "Bulk upload questions"} onClose={closeImport}>
          <div className="space-y-4 text-sm text-slate-700">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs font-semibold">Upload into section
                <select className="input mt-1.5" value={importSection} onChange={(e) => { setImportSection(e.target.value); setImportCheck(null); }}>
                  <option value="">Use the Section column in the file</option>
                  {sectionNames.map((name) => <option key={name} value={name}>{name}</option>)}
                </select>
              </label>
              <label className="block text-xs font-semibold">Class band
                <select className="input mt-1.5" value={importBand} onChange={(e) => { setImportBand(e.target.value); setImportCheck(null); }}>
                  <option value="">Use the Class Band column in the file</option>
                  {BANDS.map(([b, label]) => <option key={b} value={b}>{label}</option>)}
                </select>
              </label>
            </div>
            {(importSection || importBand) && <p className="rounded-xl border border-indigo-200 bg-indigo-50 p-3 text-xs text-indigo-900">Every question in the file goes to {importSection ? <b>{importSection}</b> : "its own section"}{importBand ? <> for <b>{BANDS.find(([b]) => b === importBand)?.[1]}</b></> : ""}. The file&rsquo;s {[importSection && "Section", importBand && "Class Band"].filter(Boolean).join(" and ")} column is ignored.</p>}
            <p>Use one workbook for multiple subjects, class bands and sections. Leave <b>Subject</b> blank for shared questions and <b>Class Band</b> blank for all classes. Class bands: 3-5, 6-8, 9-12, higher. Each candidate gets their matching band. Required columns: Question, Option A–D, Correct Option (A–D). Section and Marks are optional.</p>
            <a className="btn-ghost inline-flex" href={`/api/v1/stre/admin/questions/import-template/?exam=${exam}`}><Icon name="download" size={15} className="mr-2" />Download Excel template</a>
            <label className="block text-xs font-semibold">Question workbook (.xlsx or .csv)
              <input className="input mt-1.5" type="file" accept=".xlsx,.csv" onChange={(e) => { setImportFile(e.target.files?.[0] ?? null); setImportCheck(null); }} />
            </label>
            {importCheck && <div className={`rounded-xl border p-3 ${importCheck.invalid ? "border-amber-200 bg-amber-50" : "border-emerald-200 bg-emerald-50"}`}>
              <p className="font-semibold">Preview: {importCheck.valid} valid of {importCheck.total} rows</p>
              {importCheck.errors.length > 0 && <ul className="mt-2 max-h-32 list-disc overflow-auto pl-5 text-xs">{importCheck.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>}
              <ul className="mt-2 max-h-28 overflow-auto text-xs">{importCheck.preview.map((q, i) => <li key={i}>{q.subject || "All subjects"} · {q.class_band || "All classes"} · {q.section || "General"}: {q.question}</li>)}</ul>
            </div>}
            <div className="flex justify-end gap-2">
              {importCheck && importCheck.valid > 0 && importCheck.invalid === 0 && <button type="button" disabled={importBusy} className="btn-primary" onClick={() => void runImport(false)}>{importBusy ? <Spinner /> : "Import all questions"}</button>}
              <button type="button" disabled={!importFile || importBusy} className="btn-ghost" onClick={() => void runImport(true)}>{importBusy ? <Spinner /> : "Validate file"}</button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
