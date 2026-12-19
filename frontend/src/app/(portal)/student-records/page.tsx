"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { today } from "@/lib/resources";
import type { Paginated } from "@/lib/types";

type Student = { id: string; admission_no: string; user: { first_name: string; last_name: string } };
type Certificate = { id: string; number: string; kind: string; issued_on: string; snapshot: { school: string; school_address: string; student: string; admission_no: string; class_level: string; left_on: string | null } };
type RecordData = { student_name: string; admission_no: string; documents: { kind: string; reference: string; verified: boolean }[]; withdrawal: { left_on: string; reason: string } | null; certificates: Certificate[] };
const documentKinds = { birth: "Birth certificate", prior_record: "Prior school record", address: "Address proof", other: "Other document" };

export default function StudentRecordsPage() {
  const [students, setStudents] = useState<Student[]>([]);
  const [student, setStudent] = useState("");
  const [records, setRecords] = useState<RecordData>();
  const [printing, setPrinting] = useState<Certificate>();
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(callback: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try { await callback(); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not update the student record."); }
    finally { setBusy(false); }
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = String(new FormData(event.currentTarget).get("search") || "");
    void run(async () => {
      const data = await api<Paginated<Student>>(`/students/?${new URLSearchParams({ search: query, page_size: "50" })}`);
      setStudents(data.results);
      if (!data.results.length) setNotice("No matching student records.");
    });
  }

  function update(event: FormEvent<HTMLFormElement>, action: string) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = Object.fromEntries(form);
    if (action === "withdrawal" && !window.confirm("Record this withdrawal and deactivate the student's login and ID card?")) return;
    void run(async () => {
      setRecords(await api<RecordData>(`/students/${student}/records/${action}/`, { method: "POST", body, silent: true }));
      setNotice("Student record saved.");
    });
  }

  return <div className="space-y-5">
    <div className="space-y-6 print:hidden">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">Student records</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Student Documents</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">Verify student documents, record a withdrawal, and issue bonafide or transfer certificates.</p>
      </header>
      <form onSubmit={search} className="flex flex-wrap gap-2 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:p-5">
        <input className="input max-w-sm" name="search" aria-label="Student name or student number" placeholder="Student name or student number" required />
        <button className="btn-primary" disabled={busy}>Find student</button>
      </form>
      {!!students.length && <label className="block text-xs font-medium text-slate-600">Student<select className="input mt-1.5 max-w-sm" value={student} disabled={busy} onChange={(event) => {
        const id = event.target.value;
        setStudent(id);
        setRecords(undefined);
        setPrinting(undefined);
        if (id) void run(async () => setRecords(await api<RecordData>(`/students/${id}/records/`)));
      }}><option value="">Select a student</option>{students.map((item) => <option key={item.id} value={item.id}>{item.user.first_name} {item.user.last_name} ({item.admission_no})</option>)}</select></label>}
      {notice && <p role="status" className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</p>}
      {error && <p role="alert" className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
      {records && <div className="grid gap-4 lg:grid-cols-2">
        <form className="space-y-3 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm" onSubmit={(event) => update(event, "document")}>
          <h2 className="text-sm font-semibold text-slate-900">Student document verification</h2>
          <ul className="space-y-1 text-sm text-slate-600">{records.documents.map((document) => <li key={document.kind}>{documentKinds[document.kind as keyof typeof documentKinds]} · {document.verified ? "Verified" : "Pending"} · {document.reference}</li>)}</ul>
          <label className="block text-xs font-medium text-slate-600">Document<select name="kind" className="input mt-1.5">{Object.entries(documentKinds).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
          <label className="block text-xs font-medium text-slate-600">School file reference<input name="reference" required maxLength={140} className="input mt-1.5" /></label>
          <label className="block text-xs font-medium text-slate-600">Verification<select name="verified" className="input mt-1.5"><option value="false">Pending</option><option value="true">Verified</option></select></label>
          <button className="btn-primary" disabled={busy}>Save document status</button>
        </form>
        <div className="space-y-4 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Withdrawal</h2>
          {records.withdrawal ? <p className="text-sm text-slate-600">{records.withdrawal.left_on} · {records.withdrawal.reason}</p> : <form className="space-y-3" onSubmit={(event) => update(event, "withdrawal")}>
            <label className="block text-xs font-medium text-slate-600">Last day<input name="left_on" type="date" max={today()} required className="input mt-1.5" /></label>
            <label className="block text-xs font-medium text-slate-600">Reason<input name="reason" required maxLength={250} className="input mt-1.5" /></label>
            <button className="btn-ghost" disabled={busy}>Record withdrawal</button>
          </form>}
        </div>
        <div className="space-y-3 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Certificates</h2>
          <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => update(event, "certificate")}>
            <label className="text-xs font-medium text-slate-600">Certificate type<select name="kind" className="input mt-1.5" key={String(Boolean(records.withdrawal))}><option value={records.withdrawal ? "transfer" : "bonafide"}>{records.withdrawal ? "Transfer Certificate" : "Bonafide Certificate"}</option></select></label>
            <button className="btn-primary" disabled={busy || (Boolean(records.withdrawal) && records.certificates.some((item) => item.kind === "transfer"))}>Issue certificate</button>
          </form>
          {records.certificates.map((certificate) => <button key={certificate.id} type="button" className="btn-ghost mr-2" onClick={() => setPrinting(certificate)}>{certificate.number}</button>)}
        </div>
      </div>}
    </div>
    {printing && <article className="mx-auto max-w-2xl space-y-5 rounded-xl bg-white p-10 print:!shadow-none">
      <button type="button" className="btn-primary print:hidden" onClick={() => window.print()}>Print / Save PDF</button>
      <header className="text-center"><h2 className="text-2xl font-semibold">{printing.snapshot.school}</h2><p>{printing.snapshot.school_address}</p><h3 className="mt-5 text-xl font-semibold">{printing.kind === "transfer" ? "Transfer Certificate" : "Bonafide Certificate"}</h3></header>
      <p>{printing.number} · Issued {printing.issued_on}</p>
      <p>This certifies that <strong>{printing.snapshot.student}</strong>, student number {printing.snapshot.admission_no}{printing.snapshot.class_level ? `, Class ${printing.snapshot.class_level},` : ""} {printing.snapshot.left_on ? `was enrolled at this school and left on ${printing.snapshot.left_on}.` : "is enrolled at this school."}</p>
      <p className="pt-10 text-right">Authorised signatory</p>
    </article>}
  </div>;
}
