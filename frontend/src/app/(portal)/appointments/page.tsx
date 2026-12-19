"use client";

import { useEffect, useMemo, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Paginated, Row } from "@/lib/types";

type Form = { teacher: string; starts: string; ends: string; mode: string; note: string };
const blank: Form = { teacher: "", starts: "", ends: "", mode: "offline", note: "" };

const formatDate = (value: string) => new Date(value).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
const formatTime = (value: string) => new Date(value).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });

export default function AppointmentsPage() {
  const { user } = useAuth();
  const [teachers, setTeachers] = useState<Row[]>([]);
  const [items, setItems] = useState<Row[]>([]);
  const [form, setForm] = useState<Form>(blank);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = () => api<Paginated<Row>>("/parent-teacher-appointments/?page_size=100")
    .then((data) => setItems(data.results))
    .catch(() => setItems([]));

  useEffect(() => {
    if (!user) return;
    if (user.role === "parent") {
      void api<Paginated<Row>>("/auth/users/?role=teacher&page_size=200")
        .then((data) => setTeachers(data.results)).catch(() => setTeachers([]));
    }
    void load();
  }, [user]);

  const upcoming = useMemo(() => items
    .filter((item) => item.status !== "cancelled" && item.status !== "rejected" && new Date(item.starts_at) >= new Date())
    .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime()), [items]);
  const history = useMemo(() => items
    .filter((item) => !upcoming.some((next) => next.id === item.id))
    .sort((a, b) => new Date(b.starts_at).getTime() - new Date(a.starts_at).getTime()), [items, upcoming]);

  if (!user) return null;

  const update = async (id: string, body: Record<string, string>) => {
    const next = { ...body };
    if (user.role !== "parent" && (body.status === "approved" || body.status === "rejected")) {
      next.response_note = window.prompt("Optional response note", "") ?? "";
    }
    setError("");
    try {
      await api(`/parent-teacher-appointments/${id}/`, { method: "PATCH", body: next });
      setMessage("Appointment updated.");
      void load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not update appointment.");
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError("");
    try {
      await api("/parent-teacher-appointments/", {
        method: "POST",
        body: { teacher: form.teacher, starts_at: new Date(form.starts).toISOString(), ends_at: new Date(form.ends).toISOString(), mode: form.mode, note: form.note },
      });
      setMessage("Appointment request sent.");
      setForm(blank);
      void load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not send request.");
    }
  };

  const card = (item: Row, compact = false) => (
    <article key={item.id} className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-4 ${compact ? "border-slate-100 bg-white" : "border-indigo-100 bg-indigo-50/40"}`}>
      <div className="min-w-0">
        <p className="font-medium text-slate-800">{user.role === "parent" ? item.teacher_name || "Teacher" : item.parent_name || "Parent"}</p>
        <p className="text-xs text-slate-500">{formatTime(item.starts_at)}–{formatTime(item.ends_at)} · {item.mode === "online" ? "Online" : "In school"}</p>
        {item.note && <p className="mt-1 max-w-xl truncate text-xs text-slate-500">{item.note}</p>}
        {item.response_note && <p className="mt-1 text-xs text-indigo-700">Response: {item.response_note}</p>}
      </div>
      <div className="flex items-center gap-2">
        <span className="status-pill status-pill--amber">{item.status}</span>
        {user.role === "parent" && !["cancelled", "rejected"].includes(item.status) && <button className="btn-ghost !px-3 !py-1.5 text-xs" onClick={() => void update(item.id, { status: "cancelled" })}>Cancel</button>}
        {user.role !== "parent" && item.status === "requested" && <><button className="btn-primary !px-3 !py-1.5 text-xs" onClick={() => void update(item.id, { status: "approved" })}>Approve</button><button className="btn-ghost !px-3 !py-1.5 text-xs" onClick={() => void update(item.id, { status: "rejected" })}>Reject</button></>}
      </div>
    </article>
  );

  return <div className="mx-auto max-w-5xl space-y-6">
    <header><p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">Appointments</p><h1 className="mt-1 text-2xl font-semibold text-slate-900">Parent–Teacher meetings</h1><p className="mt-2 text-sm text-slate-500">{user.role === "parent" ? "Request and manage a meeting." : "Review incoming meeting requests."}</p></header>
    {user.role === "parent" && <form onSubmit={submit} className="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-2"><label className="text-xs font-medium text-slate-600">Teacher<select className="input mt-1.5" required value={form.teacher} onChange={(e) => setForm({ ...form, teacher: e.target.value })}><option value="">Select teacher</option>{teachers.map((teacher) => <option key={teacher.id} value={teacher.id}>{teacher.first_name || teacher.user?.first_name} {teacher.last_name || teacher.user?.last_name}</option>)}</select></label><label className="text-xs font-medium text-slate-600">Meeting type<select className="input mt-1.5" value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}><option value="offline">In school</option><option value="online">Online</option></select></label><label className="text-xs font-medium text-slate-600">Starts<input className="input mt-1.5" required type="datetime-local" value={form.starts} onChange={(e) => setForm({ ...form, starts: e.target.value })} /></label><label className="text-xs font-medium text-slate-600">Ends<input className="input mt-1.5" required type="datetime-local" value={form.ends} onChange={(e) => setForm({ ...form, ends: e.target.value })} /></label><label className="text-xs font-medium text-slate-600 sm:col-span-2">Note<textarea className="input mt-1.5 min-h-20" maxLength={500} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></label>{error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700 sm:col-span-2">{error}</p>}{message && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700 sm:col-span-2">{message}</p>}<button className="btn-primary sm:col-span-2 sm:w-fit">Send request</button></form>}
    {error && user.role !== "parent" && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex items-center justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-[.14em] text-indigo-600">Calendar</p><h2 className="font-semibold text-slate-900">Upcoming meetings</h2></div><span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">{upcoming.length} scheduled</span></div><div className="mt-4 space-y-4">{upcoming.length ? upcoming.map((item, index) => <div key={item.id}><p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{index === 0 || formatDate(item.starts_at) !== formatDate(upcoming[index - 1].starts_at) ? formatDate(item.starts_at) : ""}</p>{card(item)}</div>) : <p className="text-sm text-slate-500">{user.role === "parent" && !history.length ? "No meetings yet. Use the form above to request your first meeting with a teacher." : "No upcoming meetings."}</p>}</div></section>
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="font-semibold text-slate-900">{user.role === "parent" ? "Request history" : "All requests"}</h2><div className="mt-4 space-y-3">{history.length ? history.map((item) => card(item, true)) : <p className="text-sm text-slate-500">No appointment history yet.</p>}</div></section>
  </div>;
}
