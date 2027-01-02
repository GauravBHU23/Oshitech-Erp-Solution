"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Paginated, Row } from "@/lib/types";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";

interface Payment { id: string; registration_no: string; roll_no: string; name: string; mobile: string; exam_title: string; exam_mode: string; amount: string | number; method: string; method_label: string; reference: string; paid_at: string; status: string; recorded_by: string }
interface Ledger { count: number; total_amount: string | number; by_method: Record<string, { count: number; amount: string | number }>; truncated: boolean; results: Payment[] }

const METHODS: [string, string][] = [["", "All methods"], ["manual", "Recorded by exam cell"], ["cash", "Cash"], ["upi", "UPI"], ["bank", "Bank transfer"], ["cheque", "Cheque / DD"], ["other", "Other"], ["online", "Online gateway"]];
const rupees = (v: string | number) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
const when = (v: string) => new Date(v).toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });

/** Fee ledger: who paid, how much, how, when, and which admin recorded it. */
export default function StreFeePaymentsPage() {
  const [exams, setExams] = useState<Row[]>([]);
  const [f, setF] = useState({ exam: "", method: "", mode: "", from: "", to: "", q: "" });
  const [search, setSearch] = useState("");
  const [data, setData] = useState<Ledger | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => { api<Paginated<Row>>("/stre/admin/exams/?page_size=200").then((d) => setExams(d.results)).catch(() => {}); }, []);
  useEffect(() => { const t = window.setTimeout(() => setF((x) => ({ ...x, q: search.trim() })), 300); return () => window.clearTimeout(t); }, [search]);

  const query = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  const load = useCallback(async () => {
    setLoading(true);
    try { setData(await api<Ledger>(`/stre/admin/registrations/payments/${query ? `?${query}` : ""}`)); } catch { /* api() shows the error */ } finally { setLoading(false); }
  }, [query]);
  useEffect(() => { void load(); }, [load]);

  const set = (key: keyof typeof f, value: string) => setF((x) => ({ ...x, [key]: value }));
  const manual = data ? Object.entries(data.by_method).filter(([k]) => !["phonepe", "cashfree", "razorpay"].includes(k)) : [];
  const cash = data?.by_method.cash;
  const online = data ? ["phonepe", "cashfree", "razorpay"].reduce((acc, k) => ({ count: acc.count + (data.by_method[k]?.count ?? 0), amount: acc.amount + Number(data.by_method[k]?.amount ?? 0) }), { count: 0, amount: 0 }) : null;
  const filtered = Object.values(f).some(Boolean);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-700">Talent Exam (STRE)</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Fee payments</h1>
          <p className="mt-1.5 text-sm text-slate-500">Every fee received: who paid, how much, how, when, and who recorded it.</p>
        </div>
        <a className="btn-ghost !py-2.5" href={`/api/v1/stre/admin/registrations/payments/?${query ? `${query}&` : ""}export=csv`}><Icon name="download" size={15} className="mr-2" />Download CSV</a>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ["Total received", data ? rupees(data.total_amount) : "—", `${data?.count ?? 0} payment(s)`, "wallet", "bg-indigo-50 text-indigo-700"],
          ["Cash", cash ? rupees(cash.amount) : rupees(0), `${cash?.count ?? 0} payment(s)`, "wallet", "bg-emerald-50 text-emerald-700"],
          ["Recorded by exam cell", rupees(manual.reduce((a, [, v]) => a + Number(v.amount), 0)), `${manual.reduce((a, [, v]) => a + v.count, 0)} payment(s) · cash, UPI, bank…`, "check", "bg-amber-50 text-amber-700"],
          ["Online gateway", online ? rupees(online.amount) : rupees(0), `${online?.count ?? 0} payment(s)`, "shield", "bg-sky-50 text-sky-700"],
        ].map(([label, value, sub, icon, tone]) => (
          <div key={label} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center gap-3"><span className={`grid h-10 w-10 place-items-center rounded-xl ${tone}`}><Icon name={icon} size={18} /></span><p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</p></div>
            <p className="mt-3 text-2xl font-semibold tabular-nums text-slate-900">{value}</p>
            <p className="mt-0.5 text-xs text-slate-500">{sub}</p>
          </div>
        ))}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-6">
          <label className="text-xs font-semibold text-slate-700 xl:col-span-2">Search
            <span className="relative mt-1 block"><Icon name="search" size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input className="input !pl-9" placeholder="Name, registration no., roll no., mobile or receipt" value={search} onChange={(e) => setSearch(e.target.value)} /></span>
          </label>
          <label className="text-xs font-semibold text-slate-700">Method<select className="input mt-1" value={f.method} onChange={(e) => set("method", e.target.value)}>{METHODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <label className="text-xs font-semibold text-slate-700">Exam mode<select className="input mt-1" value={f.mode} onChange={(e) => set("mode", e.target.value)}><option value="">Online & offline</option><option value="offline">Offline (exam centre)</option><option value="online">Online</option></select></label>
          <label className="text-xs font-semibold text-slate-700">Paid from<input type="date" className="input mt-1" value={f.from} max={f.to || undefined} onChange={(e) => set("from", e.target.value)} /></label>
          <label className="text-xs font-semibold text-slate-700">Paid to<input type="date" className="input mt-1" value={f.to} min={f.from || undefined} onChange={(e) => set("to", e.target.value)} /></label>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <label className="text-xs font-semibold text-slate-700">Exam <select className="input ml-2 inline-block w-auto !py-1.5" value={f.exam} onChange={(e) => set("exam", e.target.value)}><option value="">All exams</option>{exams.map((x) => <option key={String(x.id)} value={String(x.id)}>{String(x.title)} ({String(x.code)})</option>)}</select></label>
          {filtered && <button type="button" className="text-xs font-semibold text-indigo-700 hover:underline" onClick={() => { setSearch(""); setF({ exam: "", method: "", mode: "", from: "", to: "", q: "" }); }}>Clear filters</button>}
        </div>
      </div>

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading && !data ? <p className="p-8 text-center text-sm text-slate-500"><Spinner className="mr-2" />Loading payments…</p> : !data?.results.length ? (
          <div className="p-10 text-center"><span className="mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-slate-100 text-slate-500"><Icon name="wallet" size={22} /></span><p className="mt-3 text-sm font-semibold text-slate-800">No payments found</p><p className="mt-1 text-xs text-slate-500">{filtered ? "Try other filters." : "Payments appear here when a fee is received."}</p></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[920px] text-left text-sm">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <tr>{["Paid on", "Candidate", "Registration / roll", "Mode", "Amount", "Method", "Receipt / reference", "Recorded by", "Receipt"].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.results.map((p) => (
                  <tr key={p.id} className="hover:bg-indigo-50/30">
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">{when(p.paid_at)}</td>
                    <td className="px-4 py-3"><b className="text-slate-900">{p.name}</b><span className="block text-xs text-slate-500">{p.mobile}</span></td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">{p.registration_no}<span className="block text-slate-500">{p.roll_no || "—"}</span></td>
                    <td className="px-4 py-3 text-xs">{p.exam_mode === "online" ? "Online" : "Offline"}</td>
                    <td className="px-4 py-3 font-semibold tabular-nums text-slate-900">{rupees(p.amount)}</td>
                    <td className="px-4 py-3"><span className={`status-pill ${p.method === "cash" ? "status-pill--green" : ["phonepe", "cashfree", "razorpay"].includes(p.method) ? "status-pill--indigo" : "status-pill--amber"}`}>{p.method_label}</span></td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">{p.reference || "—"}</td>
                    <td className="px-4 py-3 text-xs text-slate-700">{p.recorded_by}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs">
                      <a href={`/api/v1/stre/admin/registrations/${p.id}/receipt/`} className="btn-ghost !px-2.5 !py-1.5 text-xs">
                        <Icon name="download" size={14} className="mr-1" />PDF
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {data.truncated && <p className="border-t border-slate-100 p-3 text-center text-xs text-slate-500">Showing the latest 2,000 payments. Use the filters or download the CSV for all.</p>}
          </div>
        )}
      </div>
    </div>
  );
}
