"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { downloadCsv } from "@/lib/downloadCsv";
import { rupees, statusPill, today } from "@/lib/resources";
import type { Paginated, Row } from "@/lib/types";
import Icon from "@/components/Icon";

const STATUS: Record<string, [string, "green" | "amber" | "red" | "slate"]> = { paid: ["Paid", "green"], partial: ["Partly paid", "amber"], overdue: ["Overdue", "red"], unpaid: ["Unpaid", "slate"] };

function Stat({ label, value, tone = "" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
      <div className="text-xs text-slate-500">{label}</div>
      <div className={`mt-2 text-2xl font-semibold tracking-tight text-slate-900 ${tone}`}>{value}</div>
    </div>
  );
}

function CollectionExport() {
  const [start, setStart] = useState(() => `${today().slice(0, 7)}-01`);
  const [end, setEnd] = useState(today);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function download(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const dates = new URLSearchParams({ start, end });
      await downloadCsv(`/fee-payments/collection-csv/?${dates}`, `fee-collection-${start}-${end}.csv`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download the collection report.");
    } finally {
      setBusy(false);
    }
  }

  return <form onSubmit={(event) => void download(event)} className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
    <div className="flex flex-wrap items-end gap-3">
      <label className="text-xs font-medium text-slate-600">From
        <input className="input mt-1.5" type="date" required value={start} max={end} onChange={(event) => setStart(event.target.value)} />
      </label>
      <label className="text-xs font-medium text-slate-600">To
        <input className="input mt-1.5" type="date" required value={end} min={start} onChange={(event) => setEnd(event.target.value)} />
      </label>
      <button type="submit" className="btn-ghost" disabled={busy}>{busy ? "Downloading…" : "Download collection CSV"}</button>
    </div>
    {error && <p role="alert" className="mt-2 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
  </form>;
}

export default function FeesPage() {
  const { user } = useAuth();
  const isStudent = user?.role === "student";
  const [classLevel, setClassLevel] = useState("");
  const [summary, setSummary] = useState<Row | null>(null);
  const [collection, setCollection] = useState<Row | null>(null);
  const [invoices, setInvoices] = useState<Row[] | null>(null);
  const [payments, setPayments] = useState<Row[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const fail = (e: unknown) => setError(e instanceof ApiError ? e.message : "Unable to load fees.");
    api<Row>("/fee-invoices/summary/").then(setSummary).catch(fail);
    api<Paginated<Row>>(`/fee-invoices/?page_size=${isStudent ? 200 : 10}${isStudent ? "" : "&status=overdue"}`).then((d) => setInvoices(d.results)).catch(fail);
    api<Paginated<Row>>(`/fee-payments/?page_size=${isStudent ? 200 : 10}`).then((d) => setPayments(d.results)).catch(fail);
    if (!isStudent) api<Row>("/fee-payments/collection/").then(setCollection).catch(() => {});
  }, [isStudent]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-3">
        <div className="mr-auto">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">Fees</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">{isStudent ? "My Fees" : "Fees Overview"}</h1>
          <p className="mt-1.5 max-w-2xl text-sm text-slate-500">{isStudent ? "Your fee invoices, payments and receipts." : "Collection at a glance. Set up fees, generate invoices and record payments from the links below."}</p>
        </div>
        {!isStudent && (
          <div className="flex flex-wrap gap-2">
            {user?.role !== "accountant" && <Link href="/manage/fee-structures" className="btn-ghost">Fee structure</Link>}
            <Link href="/manage/fee-invoices" className="btn-ghost">Invoices</Link>
            <Link href="/manage/fee-payments" className="btn-primary">Payments & receipts</Link>
          </div>
        )}
      </div>
      {error && <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={isStudent ? "Total fees" : "Total billed"} value={rupees(summary?.total)} />
        <Stat label={isStudent ? "Net paid" : "Net collected"} value={rupees(summary?.collected)} tone="!text-emerald-600" />
        <Stat label="Balance due" value={rupees(summary?.due)} tone={Number(summary?.due) > 0 ? "!text-red-600" : ""} />
        {isStudent ? <Stat label="Overdue invoices" value={String(summary?.overdue ?? 0)} /> : <Stat label="Net collected this month" value={rupees(collection?.this_month)} />}
      </section>
      {!isStudent && <CollectionExport />}
      {!isStudent && <div className="flex flex-wrap items-end gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
        <label className="text-xs font-medium text-slate-600">Class
          <select className="input mt-1.5" value={classLevel} onChange={(event) => setClassLevel(event.target.value)}>
            <option value="">All classes</option>
            {Array.from({ length: 12 }, (_, index) => index + 1).map((level) => <option key={level} value={level}>Class {level}</option>)}
          </select>
        </label>
        <button type="button" className="btn-ghost" onClick={() => void downloadCsv(`/fee-invoices/pending-csv/?${new URLSearchParams(classLevel ? { student__class_level: classLevel } : {})}`, "pending-school-fees.csv").catch((err) => setError(err.message))}>Download pending fees CSV</button>
      </div>}

      <section className="rounded-2xl border border-slate-200/80 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
          <h2 className="text-sm font-semibold text-slate-900">{isStudent ? "My invoices" : "Overdue invoices (preview)"}</h2>
          {!isStudent && <Link href="/manage/fee-invoices" className="text-xs font-semibold text-indigo-600 hover:text-indigo-700">View all invoices →</Link>}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="bg-slate-50/80 text-[10px] uppercase tracking-[0.12em] text-slate-500"><tr>{["Invoice", ...(isStudent ? [] : ["Student"]), "Fee", "Total", "Balance", "Due", "Status"].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-100">
              {invoices === null && <tr><td colSpan={7} className="px-4 py-6 text-slate-400">Loading…</td></tr>}
              {invoices?.length === 0 && <tr><td colSpan={7} className="px-4 py-6 text-slate-400">{isStudent ? "No fee invoices yet." : "No overdue invoices. 🎉"}</td></tr>}
              {invoices?.map((inv) => (
                <tr key={inv.id}>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{inv.invoice_no}</td>
                  {!isStudent && <td className="px-4 py-3">{inv.student_name} <span className="text-xs text-slate-400">({inv.admission_no})</span></td>}
                  <td className="px-4 py-3">{inv.title}</td>
                  <td className="whitespace-nowrap px-4 py-3">{rupees(inv.total)}</td>
                  <td className="whitespace-nowrap px-4 py-3 font-semibold">{rupees(inv.balance)}</td>
                  <td className="whitespace-nowrap px-4 py-3">{inv.due_date}</td>
                  <td className="px-4 py-3">{statusPill(...(STATUS[inv.status] ?? [inv.status, "slate"]))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200/80 bg-white shadow-sm">
        <h2 className="border-b border-slate-100 px-5 py-4 text-sm font-semibold text-slate-900">{isStudent ? "My payments & receipts" : "Latest payments"}</h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="bg-slate-50/80 text-[10px] uppercase tracking-[0.12em] text-slate-500"><tr>{["Receipt", "Date", ...(isStudent ? [] : ["Student"]), "Fee", "Amount", "Mode", ""].map((h, i) => <th key={i} className="px-4 py-3">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-100">
              {payments === null && <tr><td colSpan={7} className="px-4 py-6 text-slate-400">Loading…</td></tr>}
              {payments?.length === 0 && <tr><td colSpan={7} className="px-4 py-6 text-slate-400">No payments recorded yet.</td></tr>}
              {payments?.map((p) => (
                <tr key={p.id}>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{p.receipt_no}</td>
                  <td className="whitespace-nowrap px-4 py-3">{p.paid_on}</td>
                  {!isStudent && <td className="px-4 py-3">{p.student_name}</td>}
                  <td className="px-4 py-3">{p.invoice_title}</td>
                  <td className="whitespace-nowrap px-4 py-3 font-semibold">{rupees(p.amount)}</td>
                  <td className="px-4 py-3">{String(p.mode).toUpperCase()}</td>
                  <td className="px-4 py-3 text-right"><Link href={`/fees/receipt/${p.id}`} className="resource-action-btn resource-action-btn--primary"><Icon name="printer" size={13} className="mr-1" />Receipt</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
