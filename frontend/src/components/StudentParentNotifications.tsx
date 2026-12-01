"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import Icon from "@/components/Icon";

type AlertItem = {
  key: string;
  kind: "attendance" | "homework" | "notice" | "result" | "fee";
  title: string;
  body: string;
  created_at: string;
  href: string;
  is_read: boolean;
};

type AlertFeed = { items: AlertItem[]; unread_count: number };

function timeLabel(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

export default function StudentParentNotifications() {
  const [items, setItems] = useState<AlertItem[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const unread = items.filter((item) => !item.is_read).length;

  const refresh = useCallback(async () => {
    try {
      const data = await api<AlertFeed>("/notifications/");
      setItems(data.items);
      setUnavailable(false);
    } catch {
      setUnavailable(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(refresh, 60_000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    if (!open) return;
    const onDown = (event: PointerEvent) => { if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false); };
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const toggle = async () => {
    const nextOpen = !open;
    setOpen(nextOpen);
    if (!nextOpen) return;
    const keys = items.filter((item) => !item.is_read).map((item) => item.key);
    if (!keys.length) return;
    try {
      await api("/notifications/", { method: "POST", body: { keys }, silent: true });
      setItems((current) => current.map((item) => keys.includes(item.key) ? { ...item, is_read: true } : item));
    } catch { /* Keep them unread if saving the read state failed. */ }
  };

  return <div ref={rootRef} className="relative z-[80]">
    <button type="button" onClick={() => void toggle()} aria-label={`Notifications${unread ? `, ${unread} unread` : ""}`} aria-expanded={open} className="relative grid h-10 w-10 place-items-center rounded-xl border border-slate-200 bg-white text-slate-600 shadow-sm transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700">
      <Icon name="bell" size={17} />
      {unread > 0 && !open && <span className="absolute -right-1 -top-1 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-rose-500 px-1 text-[9px] font-bold leading-none text-white">{unread > 9 ? "9+" : unread}</span>}
    </button>
    {open && <div className="fixed inset-0 z-[79] bg-slate-900/20 sm:hidden" aria-hidden="true" onClick={() => setOpen(false)} />}
    {open && <section role="dialog" aria-label="Notifications" className="fixed inset-x-3 top-[4.25rem] z-[80] flex max-h-[calc(100dvh-5.5rem)] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white text-slate-800 shadow-2xl shadow-slate-900/15 sm:absolute sm:inset-x-auto sm:right-0 sm:top-12 sm:max-h-[min(80vh,36rem)] sm:w-96">
      <header className="flex shrink-0 items-center justify-between border-b border-slate-100 px-4 py-3">
        <div><h2 className="text-sm font-semibold text-slate-900">Notifications</h2><p className="mt-0.5 text-[11px] text-slate-500">Attendance, homework, notices, results and fees</p></div>
        <button type="button" onClick={() => setOpen(false)} aria-label="Close notifications" className="grid h-8 w-8 place-items-center rounded-lg text-slate-500 hover:bg-slate-100"><Icon name="close" size={15} /></button>
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
        {loading ? <p className="px-4 py-8 text-center text-sm text-slate-500">Loading notifications…</p>
          : unavailable ? <div className="px-4 py-8 text-center"><p role="alert" className="text-sm text-rose-700">Could not load notifications.</p><button type="button" onClick={() => void refresh()} className="mt-2 text-xs font-semibold text-indigo-700 underline">Try again</button></div>
            : items.length ? <ul className="divide-y divide-slate-100">{items.map((item) => <li key={item.key}>
              <Link href={item.href} onClick={() => setOpen(false)} className={`flex gap-3 px-4 py-3 transition hover:bg-slate-50 ${item.is_read ? "" : "bg-indigo-50/40"}`}>
                <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${item.is_read ? "bg-slate-200" : "bg-indigo-500"}`} aria-hidden="true" />
                <span className="min-w-0 flex-1"><span className="block text-xs font-semibold text-slate-900">{item.title}</span><span className="mt-1 block text-xs leading-5 text-slate-600">{item.body}</span><time className="mt-1 block text-[10px] text-slate-400">{timeLabel(item.created_at)}</time></span>
              </Link>
            </li>)}</ul>
              : <p className="px-4 py-10 text-center text-sm text-slate-500">No new notifications.</p>}
      </div>
      <footer className="border-t border-slate-100 px-4 py-2 text-[10px] text-slate-500">Updates refresh automatically every minute.</footer>
    </section>}
  </div>;
}
