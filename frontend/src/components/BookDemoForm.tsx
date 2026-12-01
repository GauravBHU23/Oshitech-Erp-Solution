"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreCaptcha, { type CaptchaValue } from "@/components/StreCaptcha";
import TurnstileWidget from "@/components/TurnstileWidget";

export default function BookDemoForm() {
  const localNow = new Date();
  localNow.setMinutes(localNow.getMinutes() - localNow.getTimezoneOffset());
  const minDateTime = localNow.toISOString().slice(0, 16);
  const [form, setForm] = useState({ name: "", email: "", phone: "", school: "", preferredTime: "" });
  const [captcha, setCaptcha] = useState<CaptchaValue>({ captcha_id: "", captcha: "" });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reference, setReference] = useState("");
  const [trackingToken, setTrackingToken] = useState("");

  const set = (key: keyof typeof form) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setForm((current) => ({ ...current, [key]: event.target.value }));

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (captcha.captcha.trim().length !== 5 || !turnstileToken) {
      setError("Please complete both security checks.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const when = new Date(form.preferredTime).toLocaleString();
      const result = await api<{ id: string; tracking_token: string }>("/support-requests/", {
        method: "POST",
        body: {
          name: form.name,
          email: form.email,
          phone: form.phone,
          category: "demo",
          subject: `Product demo request: ${form.school}`,
          message: `School: ${form.school}\nPreferred time: ${when}\n\nPlease contact me to arrange an Oshitech ERP demo.`,
          ...captcha,
          turnstile_token: turnstileToken,
        },
      });
      setReference(result.id);
      setTrackingToken(result.tracking_token);
      toast.success("Demo request sent. Our team will contact you.");
    } catch (submitError) {
      setError(submitError instanceof ApiError ? submitError.message : "Could not send the request. Please try again.");
    } finally {
      setBusy(false);
      setTurnstileToken("");
      setReloadKey((current) => current + 1);
    }
  };

  if (reference) {
    return <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-900" role="status">
      <div className="flex items-center gap-2 font-semibold"><Icon name="check" size={18} /> Demo request sent</div>
      <p className="mt-2">We will contact you about a demo for {form.school}. Reference: {reference.slice(0, 8).toUpperCase()}.</p>
      <Link href={`/support/track/${reference}#key=${encodeURIComponent(trackingToken)}`} className="mt-3 inline-flex items-center gap-2 text-xs font-semibold underline">Track demo request<Icon name="arrow" size={13} /></Link>
      <button type="button" className="mt-3 text-xs font-semibold underline" onClick={() => { setReference(""); setForm({ name: "", email: "", phone: "", school: "", preferredTime: "" }); }}>Send another request</button>
    </div>;
  }

  return <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" aria-label="Book a product demo">
    <label className="text-sm font-medium text-slate-700">Your name<input className="input mt-1" value={form.name} onChange={set("name")} maxLength={150} autoComplete="name" required /></label>
    <label className="text-sm font-medium text-slate-700">School name<input className="input mt-1" value={form.school} onChange={set("school")} maxLength={200} required /></label>
    <label className="text-sm font-medium text-slate-700">Contact number<input className="input mt-1" type="tel" inputMode="tel" autoComplete="tel" pattern="[+0-9() .-]{8,20}" title="Enter a valid phone number." value={form.phone} onChange={set("phone")} required /></label>
    <label className="text-sm font-medium text-slate-700">Email<input className="input mt-1" type="email" autoComplete="email" value={form.email} onChange={set("email")} maxLength={254} required /></label>
    <label className="text-sm font-medium text-slate-700 sm:col-span-2">Preferred date and time<input className="input mt-1" type="datetime-local" value={form.preferredTime} onChange={set("preferredTime")} min={minDateTime} required /></label>
    <div className="sm:col-span-2"><StreCaptcha value={captcha} onChange={setCaptcha} reloadKey={reloadKey} /></div>
    <div className="sm:col-span-2"><TurnstileWidget token={turnstileToken} onChange={setTurnstileToken} reloadKey={reloadKey} /></div>
    {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 sm:col-span-2" role="alert">{error}</p>}
    <button className="btn-primary inline-flex items-center justify-center sm:col-span-2" disabled={busy}>{busy ? <><Spinner className="mr-2" />Sending…</> : <>Request a demo <Icon name="arrow" className="ml-2" size={16} /></>}</button>
    <p className="text-xs leading-5 text-slate-500 sm:col-span-2">Your details are sent to the Oshitech support inbox so the team can arrange the demo.</p>
  </form>;
}
