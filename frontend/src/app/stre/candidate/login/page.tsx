"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError, api } from "@/lib/api";
import Icon from "@/components/Icon";
import StreShell from "@/components/StreShell";
import Spinner from "@/components/Spinner";
import TurnstileWidget from "@/components/TurnstileWidget";
import StreCaptcha, { type CaptchaValue } from "@/components/StreCaptcha";

export default function StreCandidateLoginPage() {
  const router = useRouter();
  const [registrationNo, setRegistrationNo] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [captcha, setCaptcha] = useState<CaptchaValue>({ captcha_id: "", captcha: "" });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const e: Record<string, string> = {};
    if (!registrationNo.trim()) e.registration_no = "Enter your registration number.";
    if (!/^\d{8}$/.test(password.trim())) e.password = "Enter your date of birth as 8 digits, DDMMYYYY.";
    if (captcha.captcha.length !== 5) e.captcha = "Type the 5 characters shown in the image.";
    else if (!turnstileToken) e.captcha = "Please complete the verification check.";
    setErrors(e);
    if (Object.keys(e).length) return;
    setBusy(true);
    setError("");
    try {
      await api("/stre/candidate/login/", {
        method: "POST",
        body: {
          registration_no: registrationNo.trim(),
          password: password.trim(),
          captcha_id: captcha.captcha_id,
          captcha: captcha.captcha,
          turnstile_token: turnstileToken,
        },
        silent: true,
      });
      router.push("/stre/candidate/dashboard");
    } catch (err) {
      const msg = err instanceof ApiError ? err.message.replace(/^captcha:\s*/, "") : "Could not sign in. Please try again.";
      if (err instanceof ApiError && /captcha/i.test(err.message)) setErrors((x) => ({ ...x, captcha: msg }));
      setError(msg);
      setReloadKey((k) => k + 1);
    } finally {
      setBusy(false);
    }
  };

  return (
    <StreShell support={false} notices={false} wide>
      <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
        <div className="grid gap-0 lg:grid-cols-[1.18fr_0.82fr] lg:items-stretch">
          <div className="p-5 sm:p-8">
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-emerald-700">STRE Candidate Portal</p>
            <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Sign in to your exam portal</h1>
            <form onSubmit={submit} noValidate className="mt-6 space-y-5">
              <div className="grid gap-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5">
                <label className={`block text-xs font-semibold text-slate-800 ${errors.registration_no ? "has-error" : ""}`}>Registration number<span className="text-red-500"> *</span>
                  <input className="input mt-1.5 bg-white uppercase" value={registrationNo} onChange={(e) => { setRegistrationNo(e.target.value); setErrors((x) => ({ ...x, registration_no: "" })); }} placeholder="e.g. STRE2026-000123" autoComplete="username" />
                  {errors.registration_no && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.registration_no}</span>}
                </label>
                <label className={`block text-xs font-semibold text-slate-800 ${errors.password ? "has-error" : ""}`}>Password (date of birth, DDMMYYYY)<span className="text-red-500"> *</span>
                  <input className="input mt-1.5 bg-white" type="password" inputMode="numeric" maxLength={8} value={password} onChange={(e) => { setPassword(e.target.value.replace(/\D/g, "").slice(0, 8)); setErrors((x) => ({ ...x, password: "" })); }} placeholder="e.g. 15082010" autoComplete="current-password" />
                  {errors.password && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.password}</span>}
                </label>
                <StreCaptcha value={captcha} onChange={(c) => { setCaptcha(c); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={reloadKey} error={errors.captcha} />
                <TurnstileWidget token={turnstileToken} onChange={(t) => { setTurnstileToken(t); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={reloadKey} />
              </div>
              {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
              <button type="submit" disabled={busy} className="btn-primary w-full !py-3 text-sm sm:w-auto sm:px-10">{busy ? <Spinner /> : "Sign in"}</button>
            </form>
            <p className="mt-5 flex flex-wrap gap-x-4 gap-y-1 border-t border-slate-100 pt-4 text-xs text-slate-500">
              <Link href="/stre/candidate/forgot?mode=registration_no" className="font-semibold text-emerald-700">Forgot registration number?</Link>
              <Link href="/stre/candidate/forgot?mode=password" className="font-semibold text-emerald-700">Forgot password?</Link>
            </p>
            <p className="mt-2 text-xs text-slate-500">
              Portal login not enabled yet?{" "}
              <Link href="/stre/status" className="font-semibold text-emerald-700">Use your registration number &amp; mobile number instead</Link>
            </p>
          </div>

          <div aria-labelledby="stre-candidate-login-intro-title" className="bg-[#0b1f17] p-6 text-white sm:p-8">
            <h2 id="stre-candidate-login-intro-title" className="text-xs font-semibold uppercase tracking-[.16em] text-emerald-300">What you can do here</h2>
            <ul className="mt-4 space-y-2.5 text-sm text-emerald-50">
              <li className="flex items-start gap-2"><Icon name="check" size={16} className="mt-0.5 shrink-0 text-emerald-300" />Check your registration &amp; exam status</li>
              <li className="flex items-start gap-2"><Icon name="ticket" size={16} className="mt-0.5 shrink-0 text-emerald-300" />Download your admit card</li>
              <li className="flex items-start gap-2"><Icon name="award" size={16} className="mt-0.5 shrink-0 text-emerald-300" />Take your online exam, if enrolled</li>
            </ul>
            <div className="mt-6 rounded-2xl bg-white/10 p-4 text-xs leading-5 text-emerald-100">
              <p className="font-semibold text-white">Password is your date of birth</p>
              <p className="mt-1">Enter it as 8 digits in <b>DDMMYYYY</b> format — e.g. 15 Aug 2010 is <b>15082010</b>.</p>
            </div>
            <Link href="/stre" className="mt-6 inline-flex min-h-10 items-center gap-2 text-sm font-semibold text-emerald-300 transition hover:text-white">
              Go to STRE registration<Icon name="arrow" size={15} />
            </Link>
          </div>
        </div>
      </section>
    </StreShell>
  );
}
