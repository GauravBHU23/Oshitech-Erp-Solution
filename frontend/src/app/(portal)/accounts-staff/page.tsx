"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Paginated } from "@/lib/types";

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

  return <section className="max-w-xl space-y-4">
    <h1 className="text-2xl font-semibold">Accounts Staff</h1>
    <form className="space-y-4 rounded-xl bg-white p-5" onSubmit={(event) => void create(event)}>
      {user?.role === "super_admin" && <label className="block text-sm">School<select name="school" required className="input mt-1"><option value="">Select a school</option>{schools.map((school) => <option key={school.id} value={school.id}>{school.name}</option>)}</select></label>}
      <label className="block text-sm">First name<input required name="first_name" className="input mt-1" /></label>
      <label className="block text-sm">Last name<input name="last_name" className="input mt-1" /></label>
      <label className="block text-sm">Email<input required name="email" type="email" className="input mt-1" /></label>
      <label className="block text-sm">Initial password<input required name="password" type="password" minLength={10} autoComplete="new-password" className="input mt-1" /></label>
      <button type="submit" className="btn-primary" disabled={busy}>{busy ? "Creating…" : "Create Accounts Staff login"}</button>
      {notice && <p role="status" className="text-sm text-emerald-700">{notice}</p>}
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    </form>
    <Link href="/manage/users" className="btn-ghost">Manage existing accounts</Link>
  </section>;
}
