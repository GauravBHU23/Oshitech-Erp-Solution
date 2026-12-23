"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreShell from "@/components/StreShell";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
type Step = "email" | "otp" | "done";

export default function StreCandidateForgotPage() {
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [resendAt, setResendAt] = useState(0);
  const [clock, setClock] = useState(0);
  useEffect(() => {
    setClock(Date.now());
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const wait = resendAt > 0 && clock > 0 ? Math.max(0, Math.ceil((resendAt - clock) / 1000)) : 0;

  const sendOtp = async () => {
    if (!EMAIL_RE.test(email.trim())) { setError("Enter a valid email address, e.g. name@example.com."); return; }
    setBusy(true);
    setError("");
    try {
      const res = await api<{ detail: string; resend_after: number; otp_sent: boolean }>("/stre/candidate/recovery-otp/", { method: "POST", body: { email: email.trim().toLowerCase() }, silent: true });
      setResendAt(Date.now() + (res.resend_after || 60) * 1000);
      if (res.otp_sent) {
        setNotice(res.detail);
        setStep("otp");
        toast.success(res.detail);
      } else {
        setNotice("");
        setError(res.detail);
      }
    } catch (err) {
      if (err instanceof ApiError && err.retryAfterSeconds) {
        setResendAt(Date.now() + err.retryAfterSeconds * 1000);
        setError("Too many OTP requests were made. Please use the countdown before trying again.");
      } else setError(err instanceof ApiError ? err.message : "Could not send the OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const verifyOtp = async () => {
    if (!/^\d{6}$/.test(code)) { setError("Enter the 6-digit OTP from your email."); return; }
    setBusy(true);
    setError("");
    try {
      const res = await api<{ detail: string }>("/stre/candidate/forgot-registration-no/", { method: "POST", body: { email: email.trim().toLowerCase(), code }, silent: true });
      setStep("done");
      toast.success(res.detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not verify the OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return <StreShell support={false} notices={false} wide candidatePortal>
    <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
      <div className="light-hero bg-[#0b1f17] px-5 py-9 text-white sm:px-8 sm:py-11">
        <p className="text-[11px] font-bold uppercase tracking-[.2em] text-emerald-300">STRE Candidate Portal</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">Recover your registration number</h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-emerald-50/80">Your candidate portal password is your registered date of birth in DDMMYYYY format. If you have lost your registration number, recover it using your registered email.</p>
      </div>

      <div className="p-5 sm:p-8">
        {step === "email" && <div className="max-w-md space-y-4">
          <p className="text-sm leading-6 text-slate-600">Enter the email address used while registering. If it has STRE registrations, we will email the registration number(s) to it.</p>
          <label className="block text-xs font-semibold text-slate-800">Email address<span className="text-red-500"> *</span>
            <input className="input mt-1.5" type="email" inputMode="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" />
          </label>
          {notice && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-sm text-emerald-800">{notice}</p>}
          {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <button type="button" className="btn-primary w-full sm:w-auto" disabled={busy || wait > 0} onClick={sendOtp}>{busy ? <Spinner /> : wait > 0 ? `Try again in ${wait}s` : "Send OTP"}</button>
        </div>}

        {step === "otp" && <div className="max-w-md space-y-4">
          <p className="text-sm leading-6 text-slate-600">Enter the 6-digit OTP sent to <b>{email.trim()}</b> (check Spam too).</p>
          <label className="block text-xs font-semibold text-slate-800">OTP<span className="text-red-500"> *</span>
            <input className="input mt-1.5 text-center font-mono text-lg tracking-[.4em]" inputMode="numeric" autoComplete="one-time-code" maxLength={6} placeholder="••••••" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} />
          </label>
          {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <div className="flex flex-wrap items-center gap-3">
            <button type="button" className="btn-primary" disabled={busy || code.length !== 6} onClick={() => void verifyOtp()}>{busy ? <Spinner /> : "Verify OTP"}</button>
            <button type="button" className="text-xs font-semibold text-emerald-700 disabled:text-slate-400" disabled={wait > 0 || busy} onClick={sendOtp}>{wait > 0 ? `Resend in ${wait}s` : "Resend OTP"}</button>
          </div>
        </div>}

        {step === "done" && <div className="max-w-md space-y-4 text-center sm:text-left">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-emerald-50 text-emerald-700 sm:mx-0"><Icon name="check" size={26} /></span>
          <h2 className="text-lg font-semibold text-slate-900">Check your email</h2>
          <p className="text-sm leading-6 text-slate-600">If that email has any STRE registrations, the registration number has been sent to it.</p>
          <Link href="/stre/candidate/login" className="btn-primary inline-flex w-full sm:w-auto">Go to sign in</Link>
        </div>}
      </div>
    </section>
  </StreShell>;
}
