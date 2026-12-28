"use client";
import { useEffect, useState } from "react";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import { api } from "@/lib/api";
import { toast } from "@/lib/toast";

type Feedback = { id: string; name: string; designation: string; rating: number; message: string; photo_url?: string | null; is_published: boolean; created_at: string };

export default function ManageWebsiteFeedbackPage() {
  const [items, setItems] = useState<Feedback[] | null>(null);
  const [busy, setBusy] = useState("");

  const load = () => api<Feedback[]>("/manage/website-feedback/").then(setItems).catch(() => { setItems([]); toast.error("Feedback could not be loaded."); });
  useEffect(() => { load(); }, []);

  const toggle = async (item: Feedback) => {
    setBusy(item.id);
    try {
      const updated = await api<Feedback>(`/manage/website-feedback/${item.id}/`, { method: "PATCH", body: { is_published: !item.is_published } });
      setItems((list) => list?.map((row) => row.id === item.id ? updated : row) ?? null);
      toast.success(updated.is_published ? "Shown on the website." : "Hidden from the website.");
    } catch { toast.error("Could not update this feedback."); } finally { setBusy(""); }
  };

  const remove = async (item: Feedback) => {
    if (!window.confirm(`Delete feedback from ${item.name}? This cannot be undone.`)) return;
    setBusy(item.id);
    try {
      await api(`/manage/website-feedback/${item.id}/`, { method: "DELETE" });
      setItems((list) => list?.filter((row) => row.id !== item.id) ?? null);
      toast.success("Feedback deleted.");
    } catch { toast.error("Could not delete this feedback."); } finally { setBusy(""); }
  };

  const published = items?.filter((i) => i.is_published) ?? [];
  const average = published.length ? (published.reduce((sum, i) => sum + i.rating, 0) / published.length).toFixed(1) : "—";

  return <div className="space-y-5">
    <div><h1 className="text-2xl font-semibold text-slate-900">Website Feedback</h1><p className="mt-1 text-sm text-slate-500">Feedback from the public website. Published entries appear as testimonials on the Home and About pages. Hide or delete anything inappropriate.</p></div>
    {items && <div className="grid gap-3 sm:grid-cols-3">
      {[["Total", items.length], ["Shown on website", published.length], ["Average rating", average]].map(([label, value]) => <div key={label} className="card p-4"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p></div>)}
    </div>}
    {!items && <p className="text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p>}
    {items && items.length === 0 && <div className="card p-8 text-center text-sm text-slate-500">No feedback yet.</div>}
    <div className="grid gap-3 lg:grid-cols-2">
      {items?.map((item) => <article key={item.id} className={`card p-4 ${item.is_published ? "" : "opacity-70"}`}>
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">{item.photo_url ? <img src={item.photo_url} alt={`${item.name} photo`} className="h-11 w-11 shrink-0 rounded-full border border-slate-200 object-cover" /> : <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-indigo-50 text-sm font-semibold text-indigo-700">{item.name.slice(0, 1).toUpperCase()}</span>}<div className="min-w-0"><p className="font-semibold text-slate-900">{item.name}</p>{item.designation && <p className="text-xs text-slate-500">{item.designation}</p>}</div></div>
          <span className="flex shrink-0 text-amber-400" aria-label={`${item.rating} out of 5`}>{Array.from({ length: 5 }, (_, i) => <Icon key={i} name="star" size={14} className={i < item.rating ? "fill-current" : "text-slate-200"} />)}</span>
        </div>
        <p className="mt-2 whitespace-pre-line break-words text-sm leading-6 text-slate-700">{item.message}</p>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <span className="text-xs text-slate-500">{new Date(item.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })} · <span className={item.is_published ? "font-semibold text-emerald-700" : "font-semibold text-slate-500"}>{item.is_published ? "Shown" : "Hidden"}</span></span>
          <div className="flex gap-2">
            <button type="button" disabled={busy === item.id} onClick={() => toggle(item)} className="btn-ghost !py-1.5 text-xs"><Icon name={item.is_published ? "eyeOff" : "eye"} size={14} className="mr-1" />{item.is_published ? "Hide" : "Show"}</button>
            <button type="button" disabled={busy === item.id} onClick={() => remove(item)} className="inline-flex items-center rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"><Icon name="trash" size={14} className="mr-1" />Delete</button>
          </div>
        </div>
      </article>)}
    </div>
  </div>;
}
