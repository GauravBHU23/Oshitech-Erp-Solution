"use client";
import { useEffect, useState, type FormEvent } from "react";
import Icon from "@/components/Icon";
import Modal from "@/components/Modal";
import Spinner from "@/components/Spinner";
import { api } from "@/lib/api";
import { toast } from "@/lib/toast";

type Mentor = {
  id: string; name: string; designation: string; organization: string; domain: string; experience_years: number;
  bio: string; linkedin_url: string; display_order: number; is_published: boolean; photo_url: string | null;
};
type Draft = Omit<Mentor, "id" | "photo_url">;

const EMPTY: Draft = { name: "", designation: "", organization: "", domain: "", experience_years: 0, bio: "", linkedin_url: "", display_order: 0, is_published: true };

export default function ManageMentorsPage() {
  const [mentors, setMentors] = useState<Mentor[] | null>(null);
  const [editing, setEditing] = useState<Mentor | "new" | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [photo, setPhoto] = useState<File | null>(null);
  const [removePhoto, setRemovePhoto] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = () => api<Mentor[]>("/manage/mentors/").then(setMentors).catch(() => setMentors([]));
  useEffect(() => { load(); }, []);

  const open = (mentor: Mentor | "new") => {
    setEditing(mentor);
    setDraft(mentor === "new" ? { ...EMPTY, display_order: mentors?.length ?? 0 } : { ...mentor });
    setPhoto(null);
    setRemovePhoto(false);
  };

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!editing) return;
    const body = new FormData();
    Object.entries(draft).forEach(([key, value]) => body.append(key, String(value)));
    if (photo) body.append("photo", photo);
    else if (removePhoto) body.append("remove_photo", "true");
    setBusy(true);
    try {
      if (editing === "new") await api("/manage/mentors/", { method: "POST", body });
      else await api(`/manage/mentors/${editing.id}/`, { method: "PATCH", body });
      toast.success(editing === "new" ? "Mentor added." : "Mentor updated.");
      setEditing(null);
      load();
    } catch {
      // api() shows the server message.
    } finally {
      setBusy(false);
    }
  };

  const togglePublished = async (mentor: Mentor) => {
    try {
      await api(`/manage/mentors/${mentor.id}/`, { method: "PATCH", body: { is_published: !mentor.is_published } });
      toast.success(mentor.is_published ? "Hidden from the About page." : "Shown on the About page.");
      load();
    } catch { /* shown by api() */ }
  };

  const remove = async (mentor: Mentor) => {
    if (!window.confirm(`Delete mentor “${mentor.name}”? This cannot be undone.`)) return;
    try {
      await api(`/manage/mentors/${mentor.id}/`, { method: "DELETE" });
      toast.success("Mentor deleted.");
      load();
    } catch { /* shown by api() */ }
  };

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft((current) => ({ ...current, [key]: value }));

  return (
    <div className="mx-auto max-w-6xl">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Mentors</h1>
          <p className="mt-1 text-sm text-slate-500">Mentors added here appear only in the “Mentor network” section of the public About page. They are separate from school teachers.</p>
        </div>
        <button type="button" className="btn-primary" onClick={() => open("new")}><Icon name="plus" size={16} />Add mentor</button>
      </div>

      {mentors === null ? <div className="mt-10 grid place-items-center"><Spinner /></div> : mentors.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-sm font-semibold text-slate-800">No mentors yet</p>
          <p className="mt-1 text-sm text-slate-500">Add your first mentor. The Mentor network section shows on the About page once a mentor is published.</p>
        </div>
      ) : (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {mentors.map((mentor) => (
            <article key={mentor.id} className="flex flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-3">
                <div className="grid h-14 w-14 shrink-0 place-items-center overflow-hidden rounded-2xl bg-indigo-50 text-lg font-semibold text-indigo-700">
                  {mentor.photo_url ? <img src={mentor.photo_url} alt="" className="h-full w-full object-cover" /> : mentor.name.slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <h2 className="truncate text-sm font-semibold text-slate-900">{mentor.name}</h2>
                  <p className="truncate text-xs text-slate-500">{[mentor.designation, mentor.organization].filter(Boolean).join(" · ") || "—"}</p>
                  <span className={`mt-1 inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ${mentor.is_published ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>{mentor.is_published ? "Shown on About page" : "Hidden"}</span>
                </div>
              </div>
              {mentor.bio && <p className="mt-3 line-clamp-3 text-xs leading-5 text-slate-600">{mentor.bio}</p>}
              <div className="min-h-3 flex-1" />
              <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
                <button type="button" className="btn-ghost text-xs" onClick={() => open(mentor)}>Edit</button>
                <button type="button" className="btn-ghost text-xs" onClick={() => togglePublished(mentor)}>{mentor.is_published ? "Hide" : "Show"}</button>
                <button type="button" className="btn-danger ml-auto text-xs" onClick={() => remove(mentor)}>Delete</button>
              </div>
            </article>
          ))}
        </div>
      )}

      {editing && (
        <Modal title={editing === "new" ? "Add mentor" : `Edit ${editing.name}`} onClose={() => setEditing(null)}>
          <form onSubmit={save} className="grid gap-3">
            <label className="text-xs font-medium text-slate-600">Full name *<input className="input mt-1" required minLength={2} maxLength={120} value={draft.name} onChange={(e) => set("name", e.target.value)} /></label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-medium text-slate-600">Designation<input className="input mt-1" maxLength={150} placeholder="e.g. Professor" value={draft.designation} onChange={(e) => set("designation", e.target.value)} /></label>
              <label className="text-xs font-medium text-slate-600">Organisation<input className="input mt-1" maxLength={150} placeholder="e.g. IIT (BHU)" value={draft.organization} onChange={(e) => set("organization", e.target.value)} /></label>
              <label className="text-xs font-medium text-slate-600">Expertise<input className="input mt-1" maxLength={150} placeholder="e.g. Physics, Robotics" value={draft.domain} onChange={(e) => set("domain", e.target.value)} /></label>
              <label className="text-xs font-medium text-slate-600">Experience (years)<input className="input mt-1" type="number" min={0} max={70} value={draft.experience_years} onChange={(e) => set("experience_years", Number(e.target.value) || 0)} /></label>
            </div>
            <label className="text-xs font-medium text-slate-600">About the mentor<textarea className="input mt-1 min-h-28" maxLength={1200} value={draft.bio} onChange={(e) => set("bio", e.target.value)} /><span className="mt-1 block text-right text-[10px] text-slate-400">{draft.bio.length}/1200</span></label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-medium text-slate-600">LinkedIn URL<input className="input mt-1" type="url" placeholder="https://linkedin.com/in/…" value={draft.linkedin_url} onChange={(e) => set("linkedin_url", e.target.value)} /></label>
              <label className="text-xs font-medium text-slate-600">Display order<input className="input mt-1" type="number" min={0} value={draft.display_order} onChange={(e) => set("display_order", Number(e.target.value) || 0)} /></label>
            </div>
            <label className="text-xs font-medium text-slate-600">Photo (JPG, PNG or WebP, up to 5 MB)<input className="input mt-1" type="file" accept="image/jpeg,image/png,image/webp,image/gif" onChange={(e) => { setPhoto(e.target.files?.[0] ?? null); setRemovePhoto(false); }} /></label>
            {editing !== "new" && editing.photo_url && !photo && <label className="flex items-center gap-2 text-xs text-slate-600"><input type="checkbox" checked={removePhoto} onChange={(e) => setRemovePhoto(e.target.checked)} />Remove current photo</label>}
            <label className="flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={draft.is_published} onChange={(e) => set("is_published", e.target.checked)} />Show on the About page</label>
            <div className="mt-2 flex justify-end gap-2">
              <button type="button" className="btn-ghost" onClick={() => setEditing(null)}>Cancel</button>
              <button type="submit" className="btn-primary" disabled={busy}>{busy ? "Saving…" : editing === "new" ? "Add mentor" : "Save changes"}</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
