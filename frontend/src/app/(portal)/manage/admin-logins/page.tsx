"use client";

import { useEffect, useMemo, useState } from "react";
import Spinner from "@/components/Spinner";
import { deviceText, formatWhen } from "@/components/LoginActivityCard";
import { api } from "@/lib/api";
import type { LoginRecord } from "@/lib/auth";

type Row = LoginRecord & { user: { id: string; name: string; email: string; role: string; school: string } };
const ROLE = { super_admin: "Super Admin", school_admin: "School Admin" } as Record<string, string>;

export default function AdminLoginsPage() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [query, setQuery] = useState("");

  useEffect(() => { api<{ results: Row[] }>("/auth/admin-logins/").then((d) => setRows(d.results)).catch(() => setRows([])); }, []);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!rows || !q) return rows ?? [];
    return rows.filter((r) => [r.user.name, r.user.email, r.user.school, r.ip_address, r.location, deviceText(r)].join(" ").toLowerCase().includes(q));
  }, [rows, query]);

  return <div className="mx-auto max-w-7xl">
    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div><h1 className="text-2xl font-semibold text-slate-900">Admin Sign-ins</h1><p className="mt-1 text-sm text-slate-500">Who signed in to the admin portals, when, from which device, IP address and place. Latest 200 sign-ins.</p></div>
      <input className="input sm:max-w-xs" placeholder="Search name, email, IP, place…" value={query} onChange={(e) => setQuery(e.target.value)} />
    </div>
    {rows === null ? <div className="mt-10 grid place-items-center"><Spinner /></div> : shown.length === 0 ? <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">{rows.length ? "No sign-ins match your search." : "No admin sign-ins recorded yet."}</div> : (
      <div className="mt-6 overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full min-w-[860px] text-left text-sm">
          <thead className="bg-slate-50 text-xs text-slate-500"><tr><th className="px-4 py-3 font-semibold">When</th><th className="px-4 py-3 font-semibold">Admin</th><th className="px-4 py-3 font-semibold">Device</th><th className="px-4 py-3 font-semibold">IP address</th><th className="px-4 py-3 font-semibold">Location</th></tr></thead>
          <tbody className="divide-y divide-slate-100">{shown.map((r) => <tr key={r.id} className="align-top">
            <td className="whitespace-nowrap px-4 py-3 text-slate-700">{formatWhen(r.created_at)}</td>
            <td className="px-4 py-3"><p className="font-medium text-slate-900">{r.user.name}</p><p className="text-xs text-slate-500">{r.user.email}</p><p className="mt-0.5 text-[11px] font-semibold text-indigo-600">{ROLE[r.user.role] ?? r.user.role}{r.user.school ? ` · ${r.user.school}` : ""}</p></td>
            <td className="px-4 py-3 text-slate-700">{deviceText(r)}</td>
            <td className="px-4 py-3 font-mono text-xs text-slate-700">{r.ip_address || "—"}</td>
            <td className="px-4 py-3 text-slate-700">{r.location || "Not available"}</td>
          </tr>)}</tbody>
        </table>
      </div>
    )}
  </div>;
}
