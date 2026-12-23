"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Icon from "@/components/Icon";
import { api } from "@/lib/api";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";

type TicketStatus = {
  id: string;
  category: string;
  subject: string;
  status: "open" | "in_progress" | "resolved";
  created_at: string;
  updated_at: string;
};

const statusLabel: Record<TicketStatus["status"], string> = {
  open: "Received",
  in_progress: "In progress",
  resolved: "Resolved",
};

export default function SupportTicketTrackingPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [ticket, setTicket] = useState<TicketStatus | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = new URLSearchParams(window.location.hash.slice(1)).get("key");
    if (!token) {
      setError("This tracking link is incomplete. Open the link from your request confirmation.");
      setLoading(false);
      return;
    }
    api<TicketStatus>(`/support-requests/${encodeURIComponent(id)}/track/`, {
      headers: { "X-Ticket-Token": token },
      silent: true,
    }).then(setTicket).catch(() => {
      setError("We could not verify this tracking link. Please use the link shown after submitting your request.");
    }).finally(() => setLoading(false));
  }, [id]);

  const date = (value?: string) => value ? new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata",
  }).format(new Date(value)) : "—";

  return <><SiteHeader /><main className="support-page min-h-[70vh] bg-slate-50 px-4 py-10 sm:px-6 sm:py-16">
    <section className="support-panel mx-auto max-w-2xl overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl shadow-slate-900/5">
      <div className="light-hero bg-[#172238] px-6 py-7 text-white sm:px-9">
        <div className="flex items-center justify-between">
          <Link href="/support" className="inline-flex items-center gap-2 text-xs font-medium text-slate-300 transition hover:text-white"><Icon name="arrow" className="rotate-180" size={14} />Support</Link>
        </div>
        <p className="mt-6 text-[10px] font-bold uppercase tracking-[.18em] text-cyan-200">Oshitech support</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">Track your request</h1>
        <p className="mt-2 text-sm leading-6 text-slate-300">Check the latest status using your private tracking link.</p>
      </div>
      <div className="px-6 py-8 sm:px-9">
        {loading ? <div className="flex items-center gap-3 text-sm text-slate-500"><span className="h-5 w-5 animate-spin rounded-full border-2 border-indigo-100 border-t-indigo-600" />Loading request status…</div> : error ? <div role="alert" className="rounded-xl border border-red-100 bg-red-50 p-4 text-sm leading-6 text-red-700">{error}<div><Link href="/support" className="mt-2 inline-flex font-semibold underline">Submit a new support request</Link></div></div> : ticket ? <>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <div><p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Reference</p><p className="mt-1 font-mono text-sm font-semibold text-slate-800">{ticket.id.slice(0, 8).toUpperCase()}</p></div>
            <span className={`rounded-full px-3 py-1.5 text-xs font-semibold ${ticket.status === "resolved" ? "bg-emerald-100 text-emerald-800" : ticket.status === "in_progress" ? "bg-blue-100 text-blue-800" : "bg-amber-100 text-amber-800"}`}>{statusLabel[ticket.status]}</span>
          </div>
          <dl className="mt-5 divide-y divide-slate-100 rounded-2xl border border-slate-200 px-4">
            <div className="flex justify-between gap-4 py-3 text-sm"><dt className="text-slate-500">Topic</dt><dd className="text-right font-medium text-slate-800">{ticket.category}</dd></div>
            <div className="flex justify-between gap-4 py-3 text-sm"><dt className="text-slate-500">Subject</dt><dd className="text-right font-medium text-slate-800">{ticket.subject}</dd></div>
            <div className="flex justify-between gap-4 py-3 text-sm"><dt className="text-slate-500">Submitted</dt><dd className="text-right text-slate-700">{date(ticket.created_at)}</dd></div>
            <div className="flex justify-between gap-4 py-3 text-sm"><dt className="text-slate-500">Last updated</dt><dd className="text-right text-slate-700">{date(ticket.updated_at)}</dd></div>
          </dl>
          <p className="mt-4 text-xs leading-5 text-slate-500">The support team will reply to the email address you provided.</p>
        </> : null}
      </div>
    </section>
  </main><MarketingFooter /></>;
}
