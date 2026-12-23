"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import type { Paginated } from "@/lib/types";
import PasswordInput from "@/components/PasswordInput";

type Student = { id: string; user: { first_name: string; last_name: string }; roll_no: string; admission_no: string; class_level: string; classroom_name?: string; is_active: boolean };
type LinkRow = { id: string; is_active: boolean; parent: { id: string; name: string; email: string; phone: string }; student: { id: string; name: string; roll_no: string; admission_no: string; class_level: string; classroom: string } };

export default function ParentAccessPage() {
  const { user } = useAuth();
  const [students, setStudents] = useState<Student[]>([]);
  const [links, setLinks] = useState<LinkRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [form, setForm] = useState({ student: "", first_name: "", last_name: "", email: "", phone: "", password: "" });

  const refresh = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [studentData, linkData] = await Promise.all([
        api<Paginated<Student> | Student[]>("/students/?page_size=200&is_active=true"),
        api<LinkRow[]>("/parent-links/"),
      ]);
      const records = Array.isArray(studentData) ? studentData : studentData.results;
      setStudents(records.filter((item) => item.is_active));
      setLinks(linkData);
        setForm((current) => ({ ...current, student: current.student || records.find((item) => item.is_active)?.id || "" }));
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load parent access."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { if (user?.role === "school_admin") void refresh(); }, [refresh, user?.role]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setNotice(""); setError("");
    try {
      const result = await api<LinkRow>("/parent-links/", { method: "POST", body: form });
      setLinks((current) => [result, ...current]);
      setNotice(`Parent access linked for ${result.student.name}.`);
      setForm((current) => ({ ...current, first_name: "", last_name: "", email: "", phone: "", password: "" }));
    } catch (e) { setError(e instanceof Error ? e.message : "Could not link this parent."); }
    finally { setBusy(false); }
  };

  const revoke = async (link: LinkRow) => {
    setError(""); setNotice("");
    try {
      await api(`/parent-links/${link.id}/`, { method: "DELETE" });
      setLinks((current) => current.map((item) => item.id === link.id ? { ...item, is_active: false } : item));
      setNotice(`Parent access removed for ${link.student.name}.`);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not remove parent access."); }
  };

  if (user?.role !== "school_admin") return <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">Only a school admin can manage parent access.</div>;
  return <div className="mx-auto max-w-5xl space-y-6">
    <header><p className="text-xs font-semibold uppercase tracking-[0.15em] text-indigo-600">Family access</p><h1 className="mt-1 text-2xl font-semibold text-slate-900">Parent Access</h1><p className="mt-2 text-sm text-slate-500">Link a parent account to a student. Parents can only see children linked by your school.</p></header>
    <form onSubmit={submit} className="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-2 sm:p-6">
      <label className="block text-sm sm:col-span-2"><span className="mb-1.5 block font-medium text-slate-700">Student *</span><select className="input" required value={form.student} onChange={(e) => setForm({ ...form, student: e.target.value })}><option value="">Choose a student</option>{students.map((student) => <option key={student.id} value={student.id}>{[student.user?.first_name, student.user?.last_name].filter(Boolean).join(" ")} · {student.roll_no || student.admission_no || student.classroom_name || student.class_level}</option>)}</select></label>
      <label className="block text-sm"><span className="mb-1.5 block font-medium text-slate-700">Parent first name *</span><input className="input" required autoComplete="given-name" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></label>
      <label className="block text-sm"><span className="mb-1.5 block font-medium text-slate-700">Last name</span><input className="input" autoComplete="family-name" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></label>
      <label className="block text-sm"><span className="mb-1.5 block font-medium text-slate-700">Parent email *</span><input className="input" type="email" required autoComplete="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
      <label className="block text-sm"><span className="mb-1.5 block font-medium text-slate-700">Phone number *</span><input className="input" type="tel" required autoComplete="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
      <label className="block text-sm sm:col-span-2"><span className="mb-1.5 block font-medium text-slate-700">Temporary password <span className="font-normal text-slate-400">(required only for a new parent account)</span></span><PasswordInput className="input" autoComplete="new-password" minLength={10} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /><span className="mt-1 block text-xs text-slate-500">For an existing parent account in this school, leave this blank.</span></label>
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700 sm:col-span-2">{error}</p>}{notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800 sm:col-span-2">{notice}</p>}
      <div className="sm:col-span-2"><button className="btn-primary inline-flex items-center gap-2" disabled={busy || !students.length}>{busy && <Spinner />}<Icon name="userPlus" size={16} />Link parent to student</button>{!loading && !students.length && <p className="mt-2 text-xs text-amber-700">No active students are available to link.</p>}</div>
    </form>
    <section className="rounded-2xl border border-slate-200 bg-white shadow-sm"><div className="border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">Linked parent accounts</h2></div>{loading ? <div className="p-8 text-center text-sm text-slate-500">Loading parent links…</div> : links.length ? <div className="divide-y divide-slate-100">{links.map((link) => <div key={link.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4"><div><p className="font-medium text-slate-900">{link.parent.name || link.parent.email} <span className="font-normal text-slate-400">→</span> {link.student.name}</p><p className="mt-1 text-xs text-slate-500">{link.parent.email} · {link.student.classroom || link.student.class_level || "Class not set"}{link.student.roll_no ? ` · Roll ${link.student.roll_no}` : ""}</p></div>{link.is_active ? <button type="button" onClick={() => void revoke(link)} className="rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50">Remove access</button> : <span className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-500">Access removed</span>}</div>)}</div> : <p className="p-5 text-sm text-slate-500">No parent accounts have been linked yet.</p>}</section>
  </div>;
}
