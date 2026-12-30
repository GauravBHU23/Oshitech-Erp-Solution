"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { STRE_STATUS_TONE, formatDate, streClassLabel, streIdProofLabel, streSchoolFieldLabel, streStateLabel } from "@/lib/stre";
import { toast } from "@/lib/toast";
import type { Paginated, Row } from "@/lib/types";
import Icon from "@/components/Icon";
import Modal from "@/components/Modal";
import Spinner from "@/components/Spinner";
import StreEmailCenter from "@/components/StreEmailCenter";
import StreSnapshotGallery from "@/components/StreSnapshotGallery";
import StreEditRegistration from "@/components/StreEditRegistration";

const STATUSES = [
  ["payment_pending", "Unpaid (not confirmed)"],
  ["payment_submitted", "Payment to verify"],
  ["paid", "Paid"],
  ["admit_card_issued", "Admit card issued"],
  ["cancelled", "Cancelled"],
] as const;

function Detail({ label, value }: { label: string; value: unknown }) {
  const text = value === null || value === undefined || value === "" ? "—" : Array.isArray(value) ? value.join(", ") : String(value);
  return <div className="border-b border-slate-100 py-2"><dt className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</dt><dd className="mt-0.5 whitespace-pre-line break-words text-sm text-slate-800">{text}</dd></div>;
}

export default function StreRegistrationsPage() {
  const [exams, setExams] = useState<Row[]>([]);
  const [examsError, setExamsError] = useState("");
  const [examsLoading, setExamsLoading] = useState(true);
  const [exam, setExam] = useState("");
  const [status, setStatus] = useState("");
  const [paymentIssue, setPaymentIssue] = useState(false);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Paginated<Row> | null>(null);
  const [stats, setStats] = useState<Row | null>(null);
  const [loadError, setLoadError] = useState("");
  const [isStale, setIsStale] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [selected, setSelected] = useState<Row | null>(null);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState("");
  const [paying, setPaying] = useState<Row | null>(null);
  const [payForm, setPayForm] = useState({ method: "cash", reference: "", issue_admit_card: true });

  const loadExams = useCallback(async () => {
    setExamsLoading(true);
    setExamsError("");
    try {
      const d = await api<Paginated<Row>>("/stre/admin/exams/?page_size=200", { silent: true });
      setExams(d.results);
      setExam((current) => current || d.results[0]?.id || "");
    } catch (e) {
      setExamsError(e instanceof ApiError ? e.message : "Could not load exams.");
    } finally {
      setExamsLoading(false);
    }
  }, []);

  useEffect(() => { void loadExams(); }, [loadExams]);

  const params = useCallback((extra: Record<string, string> = {}) => {
    const qs = new URLSearchParams(extra);
    if (exam) qs.set("exam", exam);
    if (status) qs.set("status", status);
    if (paymentIssue) qs.set("payment_issue", "failed");
    if (query) qs.set("search", query);
    return qs;
  }, [exam, status, query, paymentIssue]);

  const lastConfirmed = useRef<number | null>(null);
  const load = useCallback(async (quiet = false) => {
    if (!quiet) {
      setData(null);
      setLoadError("");
    }
    try {
      const [list, st] = await Promise.all([
        api<Paginated<Row>>(`/stre/admin/registrations/?${params({ page: String(page) })}`, { silent: quiet }),
        api<Row>(`/stre/admin/registrations/stats/?${params()}`, { silent: quiet }),
      ]);
      const confirmed = Number(st.login_eligible ?? 0);
      if (quiet && lastConfirmed.current !== null && confirmed > lastConfirmed.current) {
        const increase = confirmed - lastConfirmed.current;
        toast.success(`Confirmed registrations increased by ${increase}.`);
      }
      lastConfirmed.current = confirmed;
      setData(list);
      setStats(st);
      setLoadError("");
      setIsStale(false);
      setLastUpdated(new Date());
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : "Could not load registrations.";
      if (quiet) {
        setIsStale(true);
        setLoadError(msg);
        return;
      }
      toast.error(msg);
      setLoadError(msg);
      setIsStale(false);
    }
  }, [params, page]);

  useEffect(() => { lastConfirmed.current = null; void load(); }, [load]);
  // Har minute apne aap refresh (server har 2 minute PhonePe / Cashfree se payments khud confirm karta hai)
  useEffect(() => {
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible" && !busy && !editing) void load(true);
    }, 60_000);
    return () => window.clearInterval(timer);
  }, [load, busy, editing]);

  const run = async (key: string, fn: () => Promise<string | void>, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(key);
    try {
      const msg = await fn();
      if (msg) toast.success(msg);
      await load();
    } catch { /* api() shows the error toast */ } finally {
      setBusy("");
    }
  };

  const act = (reg: Row, path: string, body: Record<string, unknown> = {}) =>
    api<Row>(`/stre/admin/registrations/${reg.id}/${path}/`, { method: "POST", body }).then((updated) => { if (selected?.id === reg.id) setSelected(updated); return updated; });

  const toggleExamPortal = async () => {
    const current = exams.find((x) => String(x.id) === exam);
    if (!current) { toast.error("Please select an exam first."); return; }
    const open = !current.online_exam_open;
    if (!window.confirm(open
      ? `Open the online exam portal for ${current.title}? Signed-in candidates can start the exam (within the exam date and time window).`
      : `Close the online exam portal for ${current.title}? Candidates can still sign in, but nobody can start the exam. Candidates already writing the exam are not interrupted.`)) return;
    setBusy("exam-portal");
    try {
      const updated = await api<Row>(`/stre/admin/exams/${exam}/`, { method: "PATCH", body: { online_exam_open: open } });
      setExams((list) => list.map((x) => (String(x.id) === exam ? { ...x, online_exam_open: updated.online_exam_open } : x)));
      toast.success(open ? "Online exam portal is now OPEN." : "Online exam portal is now CLOSED.");
    } catch { /* api() shows the error toast */ } finally {
      setBusy("");
    }
  };

  const toggleAdmitCard = async () => {
    const current = exams.find((x) => String(x.id) === exam);
    if (!current) { toast.error("Please select an exam first."); return; }
    const open = !current.admit_card_open;
    if (!window.confirm(open
      ? `Show the Admit Card link on the website for ${current.title}? It appears in the STRE menu, home page and About page.`
      : `Hide the Admit Card link from the website for ${current.title}? It disappears from the menu, home page and About page.`)) return;
    setBusy("admit-card");
    try {
      const updated = await api<Row>(`/stre/admin/exams/${exam}/`, { method: "PATCH", body: { admit_card_open: open } });
      setExams((list) => list.map((x) => (String(x.id) === exam ? { ...x, admit_card_open: updated.admit_card_open } : x)));
      toast.success(open ? "Admit Card link is now SHOWN on the website." : "Admit Card link is now HIDDEN from the website.");
    } catch { /* api() shows the error toast */ } finally {
      setBusy("");
    }
  };

  const clearExamData = async () => {
    const current = exams.find((x) => String(x.id) === exam);
    if (!current) { toast.error("Please select an exam first."); return; }
    const code = String(current.code);
    const typed = window.prompt(`Clear ALL data for ${current.title} (${code})?\n\nThis permanently deletes every registration of this exam, with their payments record, admit cards, attendance, online exam answers, proctoring snapshots, results, feedback and support tickets. The exam itself, its slots and its question bank are kept.\n\nThis cannot be undone. Type the exam code ${code} to confirm:`);
    if (typed === null) return;
    if (typed.trim().toUpperCase() !== code.toUpperCase()) { toast.error(`Not cleared — you must type ${code}.`); return; }
    setBusy("clear-exam");
    try {
      const res = await api<{ detail: string }>(`/stre/admin/exams/${exam}/clear-data/`, { method: "POST", body: { confirm: typed.trim() } });
      toast.success(res.detail);
      setSelected(null);
      await load();
    } catch { /* api() shows the error toast */ } finally {
      setBusy("");
    }
  };

  const bulkAction = async (key: string, path: string, body: Record<string, unknown>, confirmText: string) => {
    if (!exam) { toast.error("Please select an exam first."); return; }
    if (!window.confirm(confirmText)) return;
    setBusy(key);
    try {
      const res = await api<{ detail: string }>(`/stre/admin/registrations/${path}/`, { method: "POST", body: { exam, ...body } });
      toast.success(res.detail);
      await load();
    } catch { /* api() shows the error toast */ } finally {
      setBusy("");
    }
  };

  const exportCsv = async () => {
    setBusy("export");
    try {
      const res = await fetch(`/api/v1/stre/admin/registrations/export/?${params()}`, { credentials: "include" });
      if (!res.ok) throw new Error();
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = "stre-registrations.csv";
      a.click();
      URL.revokeObjectURL(url);
      toast.success("Excel (CSV) file downloaded.");
    } catch {
      toast.error("Could not export. Try again.");
    } finally {
      setBusy("");
    }
  };

  const rowActions = (r: Row) => (
    <div className="flex flex-wrap justify-end gap-1.5">
      <button className="resource-action-btn" onClick={() => { setEditing(false); setSelected(r); }}>View</button>
      {r.status !== "cancelled" && <button className="resource-action-btn" onClick={() => { setSelected(r); setEditing(true); }}>Edit</button>}
      {r.status !== "cancelled" && <button className="resource-action-btn" disabled={!!busy} title="Move this candidate between the exam centre and the online exam" onClick={() => { const to = r.exam_mode === "online" ? "offline" : "online"; void run(`mode-${r.id}`, async () => { await act(r, "change-mode", { exam_mode: to }); return `${r.registration_no} will now take the exam ${to === "online" ? "online" : "at the exam centre"}.`; }, `Change ${r.full_name}'s exam mode to ${to === "online" ? "ONLINE" : "OFFLINE (exam centre)"}?`); }}>{busy === `mode-${r.id}` ? <Spinner /> : r.exam_mode === "online" ? "Make offline" : "Make online"}</button>}
      {r.status === "payment_pending" && (r.payment_method === "phonepe" || r.payment_method === "cashfree") && r.gateway_order_id && (
        <button className="resource-action-btn" disabled={!!busy} onClick={() => run(`check-${r.id}`, async () => { const u = await act(r, "check-payment"); return String(u.message || "Payment confirmed."); })}>{busy === `check-${r.id}` ? <Spinner /> : "Check payment"}</button>
      )}
      {(r.status === "payment_pending" || r.status === "payment_submitted") && (
        <button className="resource-action-btn resource-action-btn--primary" disabled={!!busy} onClick={() => { setPayForm({ method: r.status === "payment_submitted" ? "upi" : "cash", reference: String(r.payment_reference || ""), issue_admit_card: true }); setPaying(r); }}>{r.status === "payment_submitted" ? "Verify payment" : "Record payment"}</button>
      )}
      {r.status === "paid" && (
        <button className="resource-action-btn resource-action-btn--primary" disabled={!!busy} onClick={() => run(`issue-${r.id}`, async () => { const u = await act(r, "issue-admit-card", { send: true }); return u.email_sent ? `Admit card ${u.roll_no} issued and emailed.` : `Admit card ${u.roll_no} issued (email could not be sent).`; })}>Issue admit card</button>
      )}
      {r.status === "admit_card_issued" && (
        <button className="resource-action-btn" disabled={!!busy} onClick={() => run(`send-${r.id}`, async () => (await api<{ detail: string }>(`/stre/admin/registrations/${r.id}/send-admit-card/`, { method: "POST" })).detail)}>{r.admit_card_sent_at ? "Resend" : "Email"} admit card</button>
      )}
    </div>
  );

  const pages = data ? Math.max(1, Math.ceil(data.count / 25)) : 1;
  const by = (stats?.by_status ?? {}) as Record<string, number>;

  return (
    <div className="space-y-5">
      <div className="portal-admin-heading flex flex-wrap items-end gap-3">
        <div className="mr-auto">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-600">Upcoming exam · STRE</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">STRE Registrations</h1>
          <p className="mt-1.5 text-sm text-slate-500">Verify payments, issue admit cards and email them to candidates.</p>
        </div>
        <div className="flex flex-wrap gap-2">
        {stats?.auto_sync && (
          <span className="inline-flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800" title="Paid online (PhonePe) payments are confirmed automatically every 2 minutes. This page refreshes itself every minute.">
            <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />
            Auto payment check ON{stats.last_payment_check ? ` · last ${new Date(stats.last_payment_check).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}` : ""}
          </span>
        )}
        <button className="btn-ghost" disabled={!!busy} onClick={() => bulkAction("issue-all", "generate-admit-cards", { send: true }, "Issue admit cards for ALL paid candidates of this exam who don't have one yet, and email them? This may take a while.")}>{busy === "issue-all" ? <Spinner /> : <><Icon name="idcard" size={15} className="mr-2" />Issue all admit cards</>}</button>
        <button className="btn-ghost" disabled={!!busy} onClick={exportCsv}>{busy === "export" ? <Spinner /> : <><Icon name="download" size={15} className="mr-2" />Export Excel</>}</button>
        </div>
      </div>

      {(() => {
        const eligible = Number(stats?.login_eligible ?? 0);
        const enabled = Number(stats?.login_enabled ?? 0);
        const loginOn = eligible > 0 && enabled === eligible;
        const loginPartial = enabled > 0 && !loginOn;
        const current = exams.find((x) => String(x.id) === exam);
        const portalOpen = !!current?.online_exam_open;
        const admitOpen = !!current?.admit_card_open;
        const Toggle = ({ on, disabled, loading, label, onClick }: { on: boolean; disabled: boolean; loading: boolean; label: string; onClick: () => void }) => (
          <button type="button" disabled={disabled} onClick={onClick} className={`${on ? "btn-ghost" : "btn-primary"} shrink-0 whitespace-nowrap !py-2 text-xs`}>
            {loading ? <Spinner /> : `Turn ${on ? "off" : "on"} ${label}`}
          </button>
        );
        const Pill = ({ on, text }: { on: boolean; text: string }) => (
          <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${on ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-600"}`}>{text}</span>
        );
        return (
          <section className="rounded-2xl border border-slate-200/80 bg-white shadow-sm">
            <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-3">
              <Icon name="shield" size={15} className="text-indigo-600" />
              <h2 className="text-sm font-semibold text-slate-900">Exam access</h2>
              <span className="text-xs text-slate-400">· separate switches for {current ? String(current.code) : "the selected exam"}</span>
            </div>
            <div className="grid divide-y divide-slate-100 md:grid-cols-3 md:divide-x md:divide-y-0">
              <div className="flex items-start gap-4 p-5">
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${loginOn || loginPartial ? "bg-emerald-50 text-emerald-600" : "bg-slate-100 text-slate-500"}`}><Icon name={loginOn || loginPartial ? "key" : "lock"} size={18} /></span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-slate-900">Candidate login</p>
                    <Pill on={loginOn || loginPartial} text={eligible === 0 ? "No candidates" : loginOn ? "On" : loginPartial ? `On · ${enabled}/${eligible}` : "Off"} />
                  </div>
                  <p className="mt-1 text-xs leading-5 text-slate-500">Lets paid candidates sign in. While off, the login page shows &ldquo;portal not open yet&rdquo;.</p>
                </div>
                <Toggle on={loginOn} disabled={!!busy || eligible === 0} loading={busy === "login-on" || busy === "login-off"} label="login"
                  onClick={() => bulkAction(loginOn ? "login-off" : "login-on", "bulk-set-login", { enabled: !loginOn }, loginOn ? "Turn OFF candidate login for everyone in this exam?" : "Turn ON candidate login for all paid candidates of this exam?")} />
              </div>
              <div className="flex items-start gap-4 p-5">
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${portalOpen ? "bg-emerald-50 text-emerald-600" : "bg-slate-100 text-slate-500"}`}><Icon name="exam" size={18} /></span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-slate-900">Online exam portal</p>
                    <Pill on={portalOpen} text={portalOpen ? "Open" : "Closed"} />
                  </div>
                  <p className="mt-1 text-xs leading-5 text-slate-500">Lets signed-in candidates start the exam, on the exam date and inside its time window.</p>
                </div>
                <Toggle on={portalOpen} disabled={!!busy || !current} loading={busy === "exam-portal"} label="exam portal" onClick={() => void toggleExamPortal()} />
              </div>
              <div className="flex items-start gap-4 p-5">
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${admitOpen ? "bg-emerald-50 text-emerald-600" : "bg-slate-100 text-slate-500"}`}><Icon name="idcard" size={18} /></span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-slate-900">Admit card link</p>
                    <Pill on={admitOpen} text={admitOpen ? "Shown" : "Hidden"} />
                  </div>
                  <p className="mt-1 text-xs leading-5 text-slate-500">Shows &ldquo;Admit Card&rdquo; in the website menu, home page and About page.</p>
                </div>
                <Toggle on={admitOpen} disabled={!!busy || !current} loading={busy === "admit-card"} label="admit card" onClick={() => void toggleAdmitCard()} />
              </div>
            </div>
          </section>
        );
      })()}

      <StreEmailCenter exam={exam} paidCount={by.paid ?? 0} onChanged={load} />

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {[["Confirmed", stats?.login_eligible ?? "—", ""], ["Unpaid (not confirmed)", by.payment_pending ?? 0, "payment_pending"], ["To verify", by.payment_submitted ?? 0, "payment_submitted"], ["Payment failed", stats?.payment_failed ?? 0, "__failed"], ["Paid", by.paid ?? 0, "paid"], ["Admit cards", by.admit_card_issued ?? 0, "admit_card_issued"], ["Collected", `₹${Number(stats?.collected ?? 0).toLocaleString("en-IN")}`, ""]].map(([label, value, key]) => (
          <button key={String(label)} type="button" disabled={!key} onClick={() => { setPage(1); if (key === "__failed") { setPaymentIssue((v) => !v); setStatus(""); } else { setPaymentIssue(false); setStatus(status === key ? "" : String(key)); } }} className={`rounded-2xl border bg-white p-3 text-left shadow-sm transition ${(key === "__failed" ? paymentIssue : key && status === key) ? "border-indigo-400 ring-2 ring-indigo-100" : "border-slate-200/80"} ${key ? "hover:border-indigo-200" : "cursor-default"}`}>
            <span className="block text-[11px] text-slate-500">{label}</span>
            <span className="mt-1 block text-xl font-semibold text-slate-900">{value}</span>
          </button>
        ))}
      </section>

      <form className="grid gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:grid-cols-[1fr_1fr_1.5fr_auto] sm:items-end" onSubmit={(e) => { e.preventDefault(); setPage(1); setQuery(search.trim()); }}>
        <label className="text-xs font-medium text-slate-600">Exam
          <select className="input mt-1.5" value={exam} onChange={(e) => { setPage(1); setExam(e.target.value); }}>
            <option value="">All exams</option>
            {exams.map((x) => <option key={x.id} value={x.id}>{x.title} ({x.code})</option>)}
          </select>
        </label>
        <label className="text-xs font-medium text-slate-600">Status
          <select className="input mt-1.5" value={status} onChange={(e) => { setPage(1); setStatus(e.target.value); }}>
            <option value="">All statuses</option>
            {STATUSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <label className="text-xs font-medium text-slate-600">Search
          <input className="input mt-1.5" type="search" placeholder="Name, reg. no, roll no, email, mobile, UTR" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
        <button className="btn-primary">Search</button>
      </form>

      {examsError && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          <span>Could not load exams: {examsError}</span>
          <button type="button" className="btn-ghost !py-1.5 text-xs" onClick={() => void loadExams()}>Retry exams</button>
        </div>
      )}

      {loadError && (
        <div role="alert" className={`flex flex-wrap items-center justify-between gap-2 rounded-2xl border px-4 py-3 text-sm ${isStale ? "border-amber-200 bg-amber-50 text-amber-900" : "border-red-200 bg-red-50 text-red-800"}`}>
          <span>{isStale ? `Showing last loaded data (stale${lastUpdated ? `, updated ${lastUpdated.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}` : ""}) — refresh failed: ${loadError}` : `Could not load registrations: ${loadError}`}</span>
          <button type="button" className="btn-ghost !py-1.5 text-xs" onClick={() => void load()}>Retry</button>
        </div>
      )}

      {!examsLoading && !examsError && exams.length === 0 && <p className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">No exam has been created yet. Go to <b>Exams & Fees</b> to create the exam, set the fee and open registration.</p>}

      <div className="hidden overflow-x-auto rounded-2xl border border-slate-200/80 bg-white shadow-sm md:block">
        <table className="w-full min-w-[880px] text-left text-sm">
          <thead className="border-b border-slate-100 bg-slate-50/80 text-[10px] uppercase tracking-[0.12em] text-slate-500">
            <tr><th className="px-4 py-3">Candidate</th><th className="px-4 py-3">Reg. / Roll no.</th><th className="px-4 py-3">Contact</th><th className="px-4 py-3">Subject</th><th className="px-4 py-3">Payment</th><th className="px-4 py-3">Status</th><th className="px-4 py-3 text-right">Actions</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100 align-top">
            {!data && !loadError && <tr><td colSpan={7} className="px-4 py-6 text-slate-400"><Spinner className="mr-2" />Loading…</td></tr>}
            {!data && loadError && <tr><td colSpan={7} className="px-4 py-8 text-center text-red-700">Failed to load registrations. Use Retry above to try again.</td></tr>}
            {data?.results.length === 0 && <tr><td colSpan={7} className="px-4 py-10 text-center text-slate-500">No registrations found.</td></tr>}
            {data?.results.map((r) => (
              <tr key={r.id} className="hover:bg-indigo-50/30">
                <td className="px-4 py-3"><b className="block font-medium text-slate-800">{r.full_name}</b><span className="text-xs text-slate-500">S/o {r.father_name}</span></td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs"><span className="block text-slate-800">{r.registration_no}</span><span className="text-indigo-600">{r.roll_no || "—"}</span></td>
                <td className="px-4 py-3 text-xs"><span className="block break-all text-slate-700">{r.email}</span><span className="text-slate-500">{r.mobile}</span></td>
                <td className="px-4 py-3 text-xs text-slate-700">{r.subject}</td>
                <td className="px-4 py-3 text-xs"><span className="block font-semibold text-slate-800">₹{Number(r.amount).toLocaleString("en-IN")}</span><span className="font-mono text-slate-500">{r.payment_reference || r.razorpay_payment_id || r.payment_method || "—"}</span></td>
                <td className="px-4 py-3"><span className={`status-pill status-pill--${STRE_STATUS_TONE[r.status] ?? "slate"}`}>{r.status_label}</span><span className="mt-1 block text-[11px] font-medium text-slate-500">{r.exam_mode === "online" ? "Online exam" : "Offline exam"}</span></td>
                <td className="px-4 py-3">{rowActions(r)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="space-y-3 md:hidden">
        {!data && !loadError && <li className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-400"><Spinner className="mr-2" />Loading…</li>}
        {!data && loadError && <li className="rounded-2xl border border-red-200 bg-red-50 p-4 text-center text-sm text-red-700">Failed to load registrations. Use Retry above to try again.</li>}
        {data?.results.length === 0 && <li className="rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500">No registrations found.</li>}
        {data?.results.map((r) => (
          <li key={r.id} className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
            <div className="flex items-start justify-between gap-2"><b className="text-sm text-slate-900">{r.full_name}</b><span className={`status-pill status-pill--${STRE_STATUS_TONE[r.status] ?? "slate"}`}>{r.status_label}</span></div>
            <p className="mt-1 font-mono text-xs text-slate-600">{r.registration_no}{r.roll_no ? ` · Roll ${r.roll_no}` : ""}</p>
            <p className="mt-1 break-all text-xs text-slate-500">{r.mobile} · {r.email}</p>
            <p className="mt-1 text-xs text-slate-500">{r.subject} · ₹{Number(r.amount).toLocaleString("en-IN")}{r.payment_reference ? ` · UTR ${r.payment_reference}` : ""}</p>
            <div className="mt-3">{rowActions(r)}</div>
          </li>
        ))}
      </ul>

      {data && data.count > 25 && (
        <div className="flex items-center justify-between text-sm"><span className="text-slate-500">Page {page} of {pages}</span><div className="flex gap-2"><button className="btn-ghost" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</button><button className="btn-ghost" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</button></div></div>
      )}

      {exam && (
        <section className="mt-4 flex flex-wrap items-center gap-4 rounded-2xl border border-dashed border-red-200 bg-white p-5">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-red-50 text-red-600"><Icon name="trash" size={18} /></span>
          <div className="min-w-0 flex-1">
            <p className="text-[10px] font-bold uppercase tracking-[.14em] text-red-500">Danger zone</p>
            <p className="text-sm font-semibold text-slate-900">Clear all data for this exam</p>
            <p className="mt-0.5 text-xs leading-5 text-slate-500">Start fresh before the next exam. Deletes every registration with its attendance, answers, snapshots, results, feedback and support tickets. The exam, slots and question bank stay.</p>
          </div>
          <button className="resource-action-btn resource-action-btn--danger" disabled={!!busy} onClick={() => void clearExamData()}>
            {busy === "clear-exam" ? <Spinner /> : "Clear all exam data"}
          </button>
        </section>
      )}

      {paying && (
        <Modal title={`Record fee · ${paying.full_name} · ${paying.registration_no}`} onClose={() => setPaying(null)}>
          <form className="space-y-4" onSubmit={(event) => {
            event.preventDefault();
            const reg = paying;
            setPaying(null);
            void run(`paid-${reg.id}`, async () => {
              const u = await act(reg, "mark-paid", payForm);
              if (!payForm.issue_admit_card) return `Fee recorded for ${reg.registration_no}. Roll number ${u.roll_no} assigned.`;
              return u.email_sent ? `Fee recorded. Admit card ${u.roll_no} issued and emailed.` : `Fee recorded. Admit card ${u.roll_no} issued (email could not be sent).`;
            });
          }}>
            <p className="rounded-xl bg-slate-50 p-3 text-sm text-slate-700">Amount: <b>₹{Number(paying.amount).toLocaleString("en-IN")}</b> · Exam mode: <b>{paying.exam_mode === "online" ? "Online" : "Offline (exam centre)"}</b></p>
            <label className="block text-xs font-semibold text-slate-800">How was the fee paid?
              <select className="input mt-1.5" value={payForm.method} onChange={(e) => setPayForm((f) => ({ ...f, method: e.target.value }))}>
                <option value="cash">Cash</option><option value="upi">UPI</option><option value="bank">Bank transfer</option><option value="cheque">Cheque / DD</option><option value="other">Other</option>
              </select>
            </label>
            <label className="block text-xs font-semibold text-slate-800">Receipt / transaction number <span className="font-normal text-slate-500">(optional)</span>
              <input className="input mt-1.5" maxLength={100} value={payForm.reference} onChange={(e) => setPayForm((f) => ({ ...f, reference: e.target.value }))} placeholder={payForm.method === "cash" ? "Cash receipt number" : "UTR / transaction ID"} />
            </label>
            <label className="flex items-start gap-3 rounded-xl border border-slate-200 p-3 text-sm text-slate-700"><input type="checkbox" className="mt-1 h-4 w-4 accent-indigo-600" checked={payForm.issue_admit_card} onChange={(e) => setPayForm((f) => ({ ...f, issue_admit_card: e.target.checked }))} /><span>Issue the admit card now and email it to the candidate</span></label>
            <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={() => setPaying(null)}>Cancel</button><button className="btn-primary">Mark as paid</button></div>
          </form>
        </Modal>
      )}

      {selected && (
        <Modal title={`${editing ? "Edit · " : ""}${selected.full_name} · ${selected.registration_no}`} onClose={() => { setSelected(null); setEditing(false); }}>
          {editing ? (
            <StreEditRegistration reg={selected} onCancel={() => setEditing(false)} onSaved={(updated) => { setSelected(updated); setEditing(false); load(); }} />
          ) : (
          <div className="space-y-4">
            {selected.status !== "cancelled" && <button type="button" className="btn-ghost w-full sm:w-auto" onClick={() => setEditing(true)}>Edit details (fix mistakes)</button>}
            <div className="flex flex-wrap items-end gap-4">
              {selected.photo_url && <img src={selected.photo_url} alt="Photo" className="h-32 w-24 rounded-lg border border-slate-200 object-cover" />}
              {selected.signature_url && <div><img src={selected.signature_url} alt="Signature" className="h-14 w-40 rounded border border-slate-200 bg-white object-contain" /><p className="mt-1 text-[10px] uppercase text-slate-500">Signature</p></div>}
              <span className={`status-pill status-pill--${STRE_STATUS_TONE[selected.status] ?? "slate"} ml-auto`}>{selected.status_label}</span>
            </div>
            <dl className="grid gap-x-4 sm:grid-cols-2">
              <Detail label="Father's name" value={selected.father_name} />
              <Detail label="Gender" value={selected.gender_label || selected.gender} />
              <Detail label="Caste category" value={selected.caste_category_label || selected.caste_category} />
              <Detail label="State" value={selected.state_label || streStateLabel(selected.state_code)} />
              <Detail label="Qualification" value={streClassLabel(selected.class_level)} />
              <Detail label={streSchoolFieldLabel(selected.class_level)} value={selected.school_name} />
              <div className="sm:col-span-2"><Detail label="Address" value={selected.address} /></div>
              <Detail label="Subject" value={selected.subject} />
              <Detail label="Email" value={selected.email} />
              <Detail label="Mobile" value={selected.mobile} />
              <Detail label="Date of birth" value={selected.date_of_birth ? formatDate(String(selected.date_of_birth)) : ""} />
              <Detail label="Candidate portal login" value={selected.login_enabled ? "Enabled" : "Disabled"} />
              <Detail label="Identity document type" value={streIdProofLabel(String(selected.id_proof_type ?? ""))} />
              <Detail label="Identity document number" value={selected.id_proof_number || selected.aadhaar_number} />
              <Detail label="Roll no." value={selected.roll_no} />
              <Detail label="Subject interest" value={selected.subject_interest} />
              <Detail label="Hobbies & interests" value={selected.interests} />
              <div className="sm:col-span-2"><Detail label="Aim of life" value={selected.aim_of_life} /></div>
              <Detail label="Fee" value={`₹${Number(selected.amount).toLocaleString("en-IN")} · ${selected.payment_method || "—"}`} />
              <Detail label="Payment reference" value={selected.payment_reference || selected.razorpay_payment_id} />
              <Detail label="Paid on" value={selected.paid_at ? formatDate(selected.paid_at) : ""} />
              <Detail label="Registered on" value={formatDate(selected.created_at)} />
            </dl>
            <StreSnapshotGallery key={selected.id} registration={String(selected.id)} />
            <div className="flex flex-wrap justify-between gap-2 border-t border-slate-100 pt-3">
              <button className="resource-action-btn resource-action-btn--danger" disabled={!!busy} onClick={() => {
                const paidWarning = selected.status === "paid" || selected.status === "admit_card_issued" ? "\n\n⚠️ This candidate has PAID the fee. Deleting removes the registration permanently (refund, if any, must be handled separately)." : "";
                const typed = window.prompt(`Delete registration ${selected.registration_no} of ${selected.full_name}? This cannot be undone.${paidWarning}\n\nType DELETE to confirm:`);
                if (typed?.trim().toUpperCase() !== "DELETE") { if (typed !== null) toast.error("Not deleted — you must type DELETE."); return; }
                run(`del-${selected.id}`, async () => { await api(`/stre/admin/registrations/${selected.id}/`, { method: "DELETE" }); setSelected(null); return `Registration ${selected.registration_no} deleted.`; });
              }}>Delete</button>
              {selected.status !== "cancelled" && selected.status !== "admit_card_issued" ? (
                <button className="resource-action-btn resource-action-btn--danger" disabled={!!busy} onClick={() => { const note = window.prompt("Reason for cancelling (optional)") ?? null; if (note === null) return; run(`cancel-${selected.id}`, async () => { await act(selected, "cancel", { note }); return "Registration cancelled."; }); }}>Cancel registration</button>
              ) : <span />}
              {rowActions(selected)}
            </div>
          </div>
          )}
        </Modal>
      )}
    </div>
  );
}
