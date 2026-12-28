"use client";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/stre";
import { toast } from "@/lib/toast";
import type { Paginated, Row } from "@/lib/types";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";

function Stars({ value }: { value: number }) {
  return (
    <span className="inline-flex items-center gap-0.5 text-amber-500">
      {[1, 2, 3, 4, 5].map((n) => (
        <Icon key={n} name="star" size={15} strokeWidth={1.5} className={n <= value ? "fill-current" : "text-slate-300"} />
      ))}
    </span>
  );
}

export default function StreFeedbackPage() {
  const [exams, setExams] = useState<Row[]>([]);
  const [exam, setExam] = useState("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [data, setData] = useState<Paginated<Row> | null>(null);

  useEffect(() => {
    api<Paginated<Row>>("/stre/admin/exams/?page_size=200").then((d) => setExams(d.results)).catch(() => {});
  }, []);

  const load = useCallback(async () => {
    const qs = new URLSearchParams({ page_size: "50" });
    if (exam) qs.set("registration__exam", exam);
    if (query) qs.set("search", query);
    try {
      setData(await api<Paginated<Row>>(`/stre/admin/feedback/?${qs}`));
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not load feedback.");
      setData({ count: 0, next: null, previous: null, results: [] });
    }
  }, [exam, query]);

  useEffect(() => { setData(null); void load(); }, [load]);

  const [busy, setBusy] = useState("");
  const remove = async (r: Row) => {
    if (!window.confirm(`Delete feedback from ${r.candidate} (${r.registration_no})? This cannot be undone.`)) return;
    setBusy(String(r.id));
    try { await api(`/stre/admin/feedback/${r.id}/`, { method: "DELETE" }); toast.success("Feedback deleted."); await load(); }
    catch { /* api() shows the request error */ }
    finally { setBusy(""); }
  };

  const rows = data?.results ?? [];
  const avg = (key: string) => (rows.length ? (rows.reduce((sum, r) => sum + Number(r[key] ?? 0), 0) / rows.length).toFixed(1) : "—");

  return (
    <div className="space-y-5">
      <div className="portal-admin-heading">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">Upcoming exam · STRE</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Exam Feedback</h1>
        <p className="mt-1.5 text-sm text-slate-500">What online candidates said about the exam experience and the portal, right after submitting.</p>
      </div>

      {exams.length === 0 && <p className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">No exam has been created yet. Go to <b>Exams & Fees</b> to create the exam, set the fee and open registration.</p>}

      <div className="flex flex-wrap items-center gap-2">
        <select className="input !w-auto" aria-label="Filter by exam" value={exam} onChange={(e) => setExam(e.target.value)}>
          <option value="">All exams</option>
          {exams.map((e) => <option key={e.id} value={e.id}>{e.title} ({e.code})</option>)}
        </select>
        <form className="ml-auto flex w-full gap-2 sm:w-auto" onSubmit={(e) => { e.preventDefault(); setQuery(search.trim()); }}>
          <input className="input sm:!w-64" type="search" placeholder="Registration no, roll no, name" value={search} onChange={(e) => setSearch(e.target.value)} />
          <button className="btn-ghost">Search</button>
        </form>
      </div>

      {data && rows.length > 0 && (
        <div className="flex flex-wrap gap-4 rounded-2xl border border-slate-200/80 bg-white p-4 text-sm text-slate-600 shadow-sm">
          <span><b className="text-slate-900">{data.count}</b> responses</span>
          <span>Avg. experience <b className="text-slate-900">{avg("rating")}</b> / 5</span>
          <span>Avg. portal design <b className="text-slate-900">{avg("design_rating")}</b> / 5</span>
        </div>
      )}

      {!data && <p className="text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p>}
      {data?.results.length === 0 && <p className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500"><Icon name="check" className="mx-auto mb-2 text-emerald-600" />No feedback yet.</p>}

      <ul className="space-y-3">
        {rows.map((r) => (
          <li key={r.id as string} className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-sm font-semibold text-slate-900">{r.candidate as string}</p>
                <p className="mt-0.5 text-xs text-slate-500"><span className="font-mono">{r.registration_no as string}</span>{r.roll_no ? ` · Roll no. ${r.roll_no}` : ""} · {r.exam as string}</p>
              </div>
              <div className="flex items-center gap-3">
                <p className="text-xs text-slate-400">{formatDate(r.submitted_at as string)}</p>
                <button className="resource-action-btn resource-action-btn--danger" disabled={!!busy} onClick={() => void remove(r)}>{busy === String(r.id) ? <Spinner /> : <><Icon name="trash" size={13} className="mr-1" />Delete</>}</button>
              </div>
            </div>
            <div className="mt-3 flex flex-wrap gap-5 text-xs text-slate-600">
              <span className="flex items-center gap-1.5">Experience <Stars value={Number(r.rating)} /></span>
              <span className="flex items-center gap-1.5">Design <Stars value={Number(r.design_rating)} /></span>
            </div>
            {!!r.comments && <p className="mt-2 whitespace-pre-line rounded-xl bg-slate-50 p-3 text-sm leading-6 text-slate-700">{r.comments as string}</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}
