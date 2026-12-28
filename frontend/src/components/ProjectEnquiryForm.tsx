"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreCaptcha, { type CaptchaValue } from "@/components/StreCaptcha";
import TurnstileWidget from "@/components/TurnstileWidget";

/** Custom ERP / software project enquiry. Support inbox me category "project" ke saath jata hai,
 *  super admin wahi se reply karta hai aur client tracking link se status dekh sakta hai. */

export const ORG_TYPES = ["School", "College / University", "Coaching institute", "Business / company", "Shop / retail", "Factory / manufacturing", "Hospital / clinic", "NGO / trust", "Other"] as const;
export const PROJECT_TYPES = ["A new ERP built for us", "Oshitech ERP customised for us", "New modules in our current system", "Website or mobile app with ERP", "Not sure yet, need advice"] as const;
export const MODULES = ["Students & admissions", "Fees & accounts", "Exams & results", "Attendance", "HR & payroll", "Inventory & stock", "Sales, billing & GST", "Purchase & vendors", "CRM & leads", "Transport", "Library", "Hostel", "Reports & dashboards", "Mobile app"] as const;
const USERS = ["Under 50", "50 to 200", "200 to 1,000", "More than 1,000"] as const;
const TIMELINES = ["As soon as possible (within 1 month)", "1 to 3 months", "3 to 6 months", "Just exploring"] as const;
const BUDGETS = ["Not decided yet", "Under ₹50,000", "₹50,000 to ₹2 lakh", "₹2 lakh to ₹5 lakh", "Above ₹5 lakh"] as const;

const EMPTY = { name: "", organisation: "", email: "", phone: "", orgType: "", projectType: "", users: "", timeline: "", budget: "", details: "" };
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Field = keyof typeof EMPTY;

/** Backend normalize_phone jaisa hi: spaces/dashes hata ke, +91 optional, 8-12 digits. */
export function isValidPhone(value: string) {
  let digits = value.trim().replace(/[\s-]/g, "");
  if (digits.startsWith("+91")) digits = digits.slice(3);
  return /^\d{8,12}$/.test(digits);
}

export function buildProjectMessage(form: typeof EMPTY, modules: string[]) {
  return [
    `Organisation: ${form.organisation.trim()}`,
    `Organisation type: ${form.orgType}`,
    `Project type: ${form.projectType}`,
    `Modules needed: ${modules.length ? modules.join(", ") : "Not selected"}`,
    `Expected users: ${form.users || "Not given"}`,
    `Timeline: ${form.timeline || "Not given"}`,
    `Budget: ${form.budget || "Not given"}`,
    "",
    "Requirements:",
    form.details.trim(),
  ].join("\n");
}

export default function ProjectEnquiryForm() {
  const [form, setForm] = useState(EMPTY);
  const [modules, setModules] = useState<string[]>([]);
  const [errors, setErrors] = useState<Partial<Record<Field | "captcha", string>>>({});
  const [captcha, setCaptcha] = useState<CaptchaValue>({ captcha_id: "", captcha: "" });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [reference, setReference] = useState("");
  const [trackingToken, setTrackingToken] = useState("");

  const set = (key: Field) => (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const value = event.target.value;
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: "" }));
  };
  const toggleModule = (name: string) => setModules((current) => current.includes(name) ? current.filter((m) => m !== name) : [...current, name]);

  const validate = () => {
    const e: Partial<Record<Field | "captcha", string>> = {};
    if (form.name.trim().length < 2) e.name = "Enter your name.";
    if (form.organisation.trim().length < 2) e.organisation = "Enter your organisation or business name.";
    if (!EMAIL_RE.test(form.email.trim())) e.email = "Enter a valid email, e.g. name@example.com.";
    if (!isValidPhone(form.phone)) e.phone = "Enter a valid phone number (8 to 12 digits, +91 optional).";
    if (!form.orgType) e.orgType = "Choose your organisation type.";
    if (!form.projectType) e.projectType = "Choose what you need.";
    if (form.details.trim().length < 20) e.details = "Describe your requirement in at least 20 characters.";
    if (captcha.captcha.trim().length !== 5) e.captcha = "Type the 5 characters shown in the image.";
    else if (!turnstileToken) e.captcha = "Please complete the verification check.";
    return e;
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const found = validate();
    if (Object.values(found).some(Boolean)) {
      setErrors(found);
      toast.error("Please correct the fields marked in red.");
      return;
    }
    setBusy(true);
    setErrors({});
    try {
      const result = await api<{ id: string; tracking_token: string }>("/support-requests/", {
        method: "POST",
        body: {
          name: form.name.trim(),
          email: form.email.trim().toLowerCase(),
          phone: form.phone.trim(),
          category: "project",
          subject: `Custom ERP project: ${form.organisation.trim()}`.slice(0, 160),
          message: buildProjectMessage(form, modules),
          ...captcha,
          turnstile_token: turnstileToken,
        },
      });
      setReference(result.id);
      setTrackingToken(result.tracking_token);
      toast.success("Project enquiry sent. Our team will contact you.");
    } catch (submitError) {
      const message = submitError instanceof ApiError ? submitError.message : "Could not send the enquiry. Please try again.";
      setErrors({ captcha: message });
      toast.error(message);
    } finally {
      setBusy(false);
      setTurnstileToken("");
      setReloadKey((current) => current + 1);
    }
  };

  if (reference) {
    return <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-900" role="status">
      <div className="flex items-center gap-2 text-base font-semibold"><Icon name="check" size={18} /> Project enquiry sent</div>
      <p className="mt-2 leading-6">Thank you. Our team will study your requirement for <b>{form.organisation.trim()}</b> and contact you on {form.email.trim()} or {form.phone.trim()}.</p>
      <p className="mt-1">Reference: <b className="font-mono">{reference.slice(0, 8).toUpperCase()}</b></p>
      <div className="mt-3 flex flex-wrap gap-4">
        <Link href={`/support/track/${reference}#key=${encodeURIComponent(trackingToken)}`} className="inline-flex items-center gap-1.5 text-xs font-semibold underline">Track this enquiry and chat with us<Icon name="arrow" size={13} /></Link>
        <button type="button" className="text-xs font-semibold underline" onClick={() => { setReference(""); setForm(EMPTY); setModules([]); }}>Send another enquiry</button>
      </div>
      <p className="mt-3 text-xs text-emerald-800">Save the tracking link: you can see our replies there.</p>
    </div>;
  }

  const err = (key: Field | "captcha") => errors[key] ? <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors[key]}</span> : null;
  const box = (key: Field) => `block text-sm font-medium text-slate-700 ${errors[key] ? "has-error" : ""}`;
  const req = <span className="text-red-500"> *</span>;
  const select = (key: Field, label: string, options: readonly string[], required = false, placeholder = "Select") =>
    <label className={box(key)}>{label}{required && req}
      <select className="input mt-1" value={form[key]} onChange={set(key)}>
        <option value="">{placeholder}</option>
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>{err(key)}
    </label>;

  return <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2" aria-label="Custom ERP project enquiry">
    <label className={box("name")}>Your name{req}<input className="input mt-1" value={form.name} onChange={set("name")} maxLength={150} autoComplete="name" />{err("name")}</label>
    <label className={box("organisation")}>Organisation / business name{req}<input className="input mt-1" value={form.organisation} onChange={set("organisation")} maxLength={150} autoComplete="organization" />{err("organisation")}</label>
    <label className={box("phone")}>Phone / WhatsApp{req}<input className="input mt-1" type="tel" inputMode="tel" autoComplete="tel" value={form.phone} onChange={set("phone")} maxLength={20} />{err("phone")}</label>
    <label className={box("email")}>Email{req}<input className="input mt-1" type="email" inputMode="email" autoComplete="email" value={form.email} onChange={set("email")} maxLength={254} />{err("email")}</label>
    {select("orgType", "Organisation type", ORG_TYPES, true)}
    {select("projectType", "What do you need?", PROJECT_TYPES, true)}

    <fieldset className="sm:col-span-2">
      <legend className="text-sm font-medium text-slate-700">Modules you need <span className="font-normal text-slate-400">(choose any)</span></legend>
      <div className="mt-2 flex flex-wrap gap-2">
        {MODULES.map((m) => {
          const on = modules.includes(m);
          return <button key={m} type="button" aria-pressed={on} onClick={() => toggleModule(m)} className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300 hover:text-indigo-700"}`}>{on && <Icon name="check" size={12} />}{m}</button>;
        })}
      </div>
    </fieldset>

    {select("users", "How many people will use it?", USERS)}
    {select("timeline", "When do you need it?", TIMELINES)}
    <div className="sm:col-span-2">{select("budget", "Approximate budget (optional)", BUDGETS, false, "Prefer not to say")}</div>

    <label className={`${box("details")} sm:col-span-2`}>Describe your requirement{req}
      <textarea className="input mt-1 min-h-[130px]" value={form.details} onChange={set("details")} maxLength={2500} placeholder="What problem should the ERP solve? Which work do you do on paper or Excel today? Any special reports, roles or approvals?" />
      <span className="mt-1 block text-right text-[11px] text-slate-400">{form.details.length}/2500</span>
      {err("details")}
    </label>

    <div className="sm:col-span-2"><StreCaptcha value={captcha} onChange={(c) => { setCaptcha(c); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={reloadKey} error={errors.captcha} /></div>
    <div className="sm:col-span-2"><TurnstileWidget token={turnstileToken} onChange={(t) => { setTurnstileToken(t); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={reloadKey} /></div>
    <button className="btn-primary inline-flex items-center justify-center !py-3 sm:col-span-2" disabled={busy}>{busy ? <><Spinner className="mr-2" />Sending…</> : <>Send project enquiry <Icon name="arrow" className="ml-2" size={16} /></>}</button>
    <p className="text-xs leading-5 text-slate-500 sm:col-span-2">Your details go only to the Oshitech team, to discuss your project. We do not share them.</p>
  </form>;
}
