"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreShell from "@/components/StreShell";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Mode = "registration_no" | "password";
type Step = "email" | "otp" | "reg_no" | "new_password" | "done";

export default function StreCandidateForgotPage() {
  const [mode, setMode] = useState<Mode>("registration_no");
  const [step, setStep] = useState<Step>("email");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("mode") === "password") {
      setMode("password");
      setStep("reg_no");
    }
  }, []);
  const [email, setEmail] = useState("");
  const [registrationNo, setRegistrationNo] = useState("");
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [wait, setWait] = useState(0);

  const switchMode = (next: Mode) => {
    setMode(next);
    setStep(next === "password" ? "reg_no" : "email");
    setError(""); setCode(""); setNewPassword(""); setConfirmPassword(""); setResetToken("");
  };

  const sendOtp = async () => {
    if (!EMAIL_RE.test(email.trim())) { setError("Enter a valid email address, e.g. name@example.com."); return; }
    if (mode === "password" && !registrationNo.trim()) { setError("Enter your registration number."); return; }
    setBusy(true);
    setError("");
    try {
      const res = await api<{ detail: string; resend_after: number }>("/stre/candidate/recovery-otp/", { method: "POST", body: { email: email.trim().toLowerCase() }, silent: true });
      setWait(res.resend_after || 60);
      setStep("otp");
      toast.success(res.detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send the OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const verifyRegNo = async () => {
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

  const verifyForPasswordReset = async () => {
    if (!/^\d{6}$/.test(code)) { setError("Enter the 6-digit OTP from your email."); return; }
    setBusy(true);
    setError("");
    try {
      const res = await api<{ reset_token: string }>("/stre/candidate/password-reset/verify/", {
        method: "POST",
        body: { registration_no: registrationNo.trim().toUpperCase(), email: email.trim().toLowerCase(), code },
        silent: true,
      });
      setResetToken(res.reset_token);
      setStep("new_password");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not verify the OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const confirmNewPassword = async () => {
    if (newPassword.length < 8) { setError("Choose a password with at least 8 characters."); return; }
    if (newPassword !== confirmPassword) { setError("Passwords do not match."); return; }
    setBusy(true);
    setError("");
    try {
      await api("/stre/candidate/password-reset/confirm/", { method: "POST", body: { reset_token: resetToken, new_password: newPassword }, silent: true });
      setStep("done");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reset your password. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <StreShell support={false} notices={false} wide>
      <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
        <div className="bg-[#0b1f17] px-5 py-9 text-white sm:px-8 sm:py-11">
          <p className="text-[11px] font-bold uppercase tracking-[.2em] text-emerald-300">STRE Candidate Portal</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">Account recovery</h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-emerald-50/80">Recover your registration number, or reset your password using the email on your registration.</p>
        </div>

        <div className="p-5 sm:p-8">
          <div className="mb-6 inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1 text-xs font-semibold">
            <button type="button" onClick={() => switchMode("registration_no")} className={`rounded-lg px-4 py-2 transition ${mode === "registration_no" ? "bg-white text-emerald-700 shadow-sm" : "text-slate-500"}`}>Forgot registration number</button>
            <button type="button" onClick={() => switchMode("password")} className={`rounded-lg px-4 py-2 transition ${mode === "password" ? "bg-white text-emerald-700 shadow-sm" : "text-slate-500"}`}>Forgot password</button>
          </div>

          {mode === "password" && step === "reg_no" && (
            <div className="max-w-md space-y-4">
              <p className="text-sm leading-6 text-slate-600">Enter your registration number and the email used while registering. We will send a one-time code to that email.</p>
              <label className="block text-xs font-semibold text-slate-800">Registration number<span className="text-red-500"> *</span>
                <input className="input mt-1.5 uppercase" value={registrationNo} onChange={(e) => setRegistrationNo(e.target.value)} placeholder="e.g. STRE2026-000123" />
              </label>
              <label className="block text-xs font-semibold text-slate-800">Email address<span className="text-red-500"> *</span>
                <input className="input mt-1.5" type="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" />
              </label>
              {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
              <button type="button" className="btn-primary w-full sm:w-auto" disabled={busy} onClick={sendOtp}>{busy ? <Spinner /> : "Send OTP"}</button>
            </div>
          )}

          {mode === "registration_no" && step === "email" && (
            <div className="max-w-md space-y-4">
              <p className="text-sm leading-6 text-slate-600">Enter the email address used while registering. If it has any STRE registrations, we will email the registration number(s) to it.</p>
              <label className="block text-xs font-semibold text-slate-800">Email address<span className="text-red-500"> *</span>
                <input className="input mt-1.5" type="email" inputMode="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" />
              </label>
              {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
              <button type="button" className="btn-primary w-full sm:w-auto" disabled={busy} onClick={sendOtp}>{busy ? <Spinner /> : "Send OTP"}</button>
            </div>
          )}

          {step === "otp" && (
            <div className="max-w-md space-y-4">
              <p className="text-sm leading-6 text-slate-600">Enter the 6-digit OTP sent to <b>{email.trim()}</b> (check Spam too).</p>
              <label className="block text-xs font-semibold text-slate-800">OTP<span className="text-red-500"> *</span>
                <input className="input mt-1.5 text-center font-mono text-lg tracking-[.4em]" inputMode="numeric" autoComplete="one-time-code" maxLength={6} placeholder="••••••" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} />
              </label>
              {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
              <div className="flex flex-wrap items-center gap-3">
                <button type="button" className="btn-primary" disabled={busy || code.length !== 6} onClick={() => void (mode === "password" ? verifyForPasswordReset() : verifyRegNo())}>{busy ? <Spinner /> : "Verify OTP"}</button>
                <button type="button" className="text-xs font-semibold text-emerald-700 disabled:text-slate-400" disabled={wait > 0 || busy} onClick={sendOtp}>{wait > 0 ? `Resend in ${wait}s` : "Resend OTP"}</button>
              </div>
            </div>
          )}

          {step === "new_password" && (
            <div className="max-w-md space-y-4">
              <p className="text-sm leading-6 text-slate-600">Choose a new password for your candidate portal sign-in.</p>
              <label className="block text-xs font-semibold text-slate-800">New password<span className="text-red-500"> *</span>
                <input className="input mt-1.5" type="password" autoComplete="new-password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="At least 8 characters" />
              </label>
              <label className="block text-xs font-semibold text-slate-800">Confirm new password<span className="text-red-500"> *</span>
                <input className="input mt-1.5" type="password" autoComplete="new-password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} placeholder="Re-enter the password" />
              </label>
              {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
              <button type="button" className="btn-primary w-full sm:w-auto" disabled={busy} onClick={confirmNewPassword}>{busy ? <Spinner /> : "Set new password"}</button>
            </div>
          )}

          {step === "done" && (
            <div className="max-w-md space-y-4 text-center sm:text-left">
              <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-emerald-50 text-emerald-700 sm:mx-0"><Icon name="check" size={26} /></span>
              <h2 className="text-lg font-semibold text-slate-900">
                {mode === "registration_no" ? "Check your email" : "Password reset"}
              </h2>
              <p className="text-sm leading-6 text-slate-600">
                {mode === "registration_no"
                  ? "If that email has any STRE registrations, the registration number has been sent to it."
                  : "Your password has been reset. You can now sign in with your new password."}
              </p>
              <Link href="/stre/candidate/login" className="btn-primary inline-flex w-full sm:w-auto">Go to sign in</Link>
            </div>
          )}
        </div>
      </section>
    </StreShell>
  );
}
