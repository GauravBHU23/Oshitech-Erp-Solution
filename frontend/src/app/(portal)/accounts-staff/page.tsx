"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Paginated } from "@/lib/types";
import PasswordInput from "@/components/PasswordInput";

export default function AccountsStaffPage() {
  const { user } = useAuth();
  const [schools, setSchools] = useState<{ id: string; name: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (user?.role === "super_admin") {
      api<Paginated<{ id: string; name: string }>>("/schools/?page_size=200").then((data) => setSchools(data.results)).catch((err) => setError(err.message));
    }
  }, [user?.role]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const { school, ...fields } = Object.fromEntries(new FormData(form));
    const schoolId = user?.role === "super_admin" ? school : user?.school;
    if (!schoolId) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api<{ email: string }>(`/schools/${schoolId}/create-accountant/`, { method: "POST", body: fields, silent: true });
      form.reset();
      setNotice(`Accounts Staff access created for ${result.email}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create the account.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="max-w-xl space-y-5">
    <div>
      <p className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">School &amp; People</p>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Fee Accountant Logins</h1>
      <p className="mt-2 text-sm leading-6 text-slate-500">Create a login for someone who manages fees and payments for {user?.role === "super_admin" ? "a school" : "your school"}.</p>
    </div>
    <form className="space-y-4 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm sm:p-6" onSubmit={(event) => void create(event)}>
      {user?.role === "super_admin" && <label className="block text-xs font-medium text-slate-600">School<select name="school" required className="input mt-1.5"><option value="">Select a school</option>{schools.map((school) => <option key={school.id} value={school.id}>{school.name}</option>)}</select></label>}
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-xs font-medium text-slate-600">First name<input required name="first_name" className="input mt-1.5" /></label>
        <label className="block text-xs font-medium text-slate-600">Last name<input name="last_name" className="input mt-1.5" /></label>
      </div>
      <label className="block text-xs font-medium text-slate-600">Email<input required name="email" type="email" className="input mt-1.5" /></label>
      <label className="block text-xs font-medium text-slate-600">Initial password<span className="block mt-1.5"><PasswordInput required name="password" minLength={10} autoComplete="new-password" className="input" /></span></label>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
        <p className="text-xs text-slate-500">They can sign in and change this password afterwards.</p>
        <button type="submit" className="btn-primary" disabled={busy}>{busy ? "Creating…" : "Create Accounts Staff login"}</button>
      </div>
      {notice && <p role="status" className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{notice}</p>}
      {error && <p role="alert" className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
    </form>
    <Link href="/manage/users" className="btn-ghost">Manage existing accounts</Link>
  </section>;
}
