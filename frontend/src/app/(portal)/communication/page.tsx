"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Message = { id: string; title: string; body: string; audience: string; class_level: string; publish_at: string; sender_name: string; send_email: boolean; is_read: boolean; delivered: boolean };
type Feed = { items: Message[]; unread_count: number };

export default function CommunicationPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<Message[]>([]);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [audience, setAudience] = useState("parents");
  const [classLevel, setClassLevel] = useState("");
  const [publishAt, setPublishAt] = useState("");
  const [sendEmail, setSendEmail] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = () => api<Feed>("/communication/").then((data) => setItems(data.items)).catch(() => setItems([]));
  useEffect(() => { if (user) void load(); }, [user]);
  if (!user) return null;
  const canSend = user.role === "school_admin" || user.role === "teacher";

  const submit = async (event: React.FormEvent) => {
    event.preventDefault(); setError(""); setNotice("");
    try {
      await api("/communication/", { method: "POST", body: { title, body, audience, class_level: classLevel, publish_at: publishAt ? new Date(publishAt).toISOString() : undefined, send_email: sendEmail } });
      setTitle(""); setBody(""); setClassLevel(""); setPublishAt(""); setNotice("Announcement scheduled successfully."); void load();
    } catch (e) { setError(e instanceof ApiError ? e.message : "Could not send announcement."); }
  };

  const markRead = async (message: Message) => {
    if (message.is_read) return;
    try { await api(`/communication/${message.id}/read/`, { method: "POST", body: {} }); setItems((current) => current.map((item) => item.id === message.id ? { ...item, is_read: true } : item)); } catch { /* keep unread */ }
  };

  return <div className="mx-auto max-w-5xl space-y-6">
    <header><p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">Smart communication</p><h1 className="mt-1 text-2xl font-semibold text-slate-900">Communication Hub</h1><p className="mt-2 text-sm text-slate-500">Announcements, parent updates and staff messages in one place.</p></header>
    {canSend && <form onSubmit={submit} className="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-2"><label className="text-xs font-medium text-slate-600">Title<input className="input mt-1.5" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} /></label><label className="text-xs font-medium text-slate-600">Audience<select className="input mt-1.5" value={audience} onChange={(e) => setAudience(e.target.value)}><option value="parents">Parents</option>{user.role === "school_admin" && <><option value="teachers">Teachers</option><option value="all">Parents and teachers</option></>}</select>{user.role === "teacher" && <span className="mt-1 block text-[11px] font-normal normal-case text-slate-400">Sent to parents of the class you select below (or all your classes, if left blank).</span>}</label><label className="text-xs font-medium text-slate-600">Class (optional)<select className="input mt-1.5" value={classLevel} onChange={(e) => setClassLevel(e.target.value)}><option value="">All classes</option>{Array.from({ length: 12 }, (_, index) => <option key={index + 1} value={String(index + 1)}>Class {index + 1}</option>)}</select></label><label className="text-xs font-medium text-slate-600">Publish at (optional)<input className="input mt-1.5" type="datetime-local" value={publishAt} onChange={(e) => setPublishAt(e.target.value)} /></label><label className="text-xs font-medium text-slate-600 sm:col-span-2">Message<textarea className="input mt-1.5 min-h-32" required maxLength={5000} value={body} onChange={(e) => setBody(e.target.value)} /></label><label className="flex items-center gap-2 text-xs text-slate-600 sm:col-span-2"><input type="checkbox" checked={sendEmail} onChange={(e) => setSendEmail(e.target.checked)} /> Send an email copy when email delivery is configured</label>{error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700 sm:col-span-2">{error}</p>}{notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700 sm:col-span-2">{notice}</p>}<button className="btn-primary sm:w-fit">Schedule announcement</button></form>}
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex items-center justify-between"><h2 className="font-semibold text-slate-900">{canSend ? "Your announcements" : "Your messages"}</h2><span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">{items.filter((item) => !item.is_read).length} unread</span></div><div className="mt-4 space-y-3">{items.length ? items.map((item) => <article key={item.id} onClick={() => void markRead(item)} className={`cursor-pointer rounded-xl border p-4 transition hover:border-indigo-200 ${item.is_read ? "border-slate-100" : "border-indigo-200 bg-indigo-50/40"}`}><div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-medium text-slate-900">{item.title}</h3><p className="mt-1 text-xs text-slate-500">From {item.sender_name} · {new Date(item.publish_at).toLocaleString("en-IN")}</p></div><span className="status-pill status-pill--indigo">{item.audience}{item.class_level ? ` · Class ${item.class_level}` : ""}</span></div><p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-600">{item.body}</p></article>) : <p className="py-8 text-center text-sm text-slate-500">No messages yet.</p>}</div></section>
  </div>;
}
