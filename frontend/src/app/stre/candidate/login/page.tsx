"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import Icon from "@/components/Icon";
import StreShell from "@/components/StreShell";
import Spinner from "@/components/Spinner";
import TurnstileWidget from "@/components/TurnstileWidget";
import StreCaptcha, { type CaptchaValue } from "@/components/StreCaptcha";
import PasswordInput from "@/components/PasswordInput";

interface StrePublicInfo { exam: { title: string; exam_date: string } | null; candidate_login_open: boolean }

function PortalNotOpenCard({ examTitle, onRecheck, checking }: { examTitle?: string; onRecheck: () => void; checking: boolean }) {
  return (
    <StreShell notices={false}>
      <section className="mx-auto max-w-2xl overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
        <div className="light-hero relative isolate overflow-hidden bg-[#0e172a] px-6 py-8 text-white sm:px-8">
          <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-violet-500/30 blur-3xl" />
          <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-indigo-400/15 blur-3xl" />
          <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-violet-200">{examTitle || "Student Talent Recognition Exam"}</p>
          <h1 className="relative mt-3 text-3xl font-semibold tracking-tight">Exam portal isn&rsquo;t open yet</h1>
          <p className="relative mt-3 max-w-lg text-sm leading-6 text-slate-300">Candidate login opens only after the exam cell allows it, usually a few days before the exam date.</p>
        </div>
        <div className="space-y-5 p-6 sm:p-8">
          <div className="flex gap-3 rounded-2xl border border-violet-100 bg-violet-50/60 p-4">
            <Icon name="lock" size={18} className="mt-0.5 shrink-0 text-violet-600" />
            <p className="text-sm leading-6 text-slate-700">The admin hasn&rsquo;t opened candidate login for this exam yet. Check back closer to your exam date, or contact the STRE exam cell if you believe this is a mistake.</p>
          </div>
          <button onClick={onRecheck} disabled={checking} className="btn-primary inline-flex items-center justify-center gap-2 !py-3 px-8 text-sm disabled:opacity-60">
            {checking ? <><Spinner />Checking…</> : "Check again"}
          </button>
        </div>
      </section>
    </StreShell>
  );
}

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
  const [portalClosed, setPortalClosed] = useState(false);
  const [publicInfo, setPublicInfo] = useState<StrePublicInfo | null>(null);
  const [checkingPortal, setCheckingPortal] = useState(false);
  const [initialCheckDone, setInitialCheckDone] = useState(false);

  const checkPortalStatus = () => {
    setCheckingPortal(true);
    return api<StrePublicInfo>("/stre/public/", { silent: true })
      .then(setPublicInfo)
      .catch(() => {})
      .finally(() => { setCheckingPortal(false); setInitialCheckDone(true); });
  };

  useEffect(() => { void checkPortalStatus(); }, []);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const e: Record<string, string> = {};
    if (!registrationNo.trim()) e.registration_no = "Enter your registration number.";
    if (!/^\d{8}$/.test(password.trim())) e.password = "Enter your date of birth as 8 digits, DDMMYYYY.";
    if (captcha.captcha.length !== 5) e.captcha = "Type the 5 characters shown in the image.";
    else if (!turnstileToken) e.captcha = "Tick “Verify you are human” below the image, then sign in.";
    setErrors(e);
    if (Object.keys(e).length) return;
    setBusy(true);
    setError("");
    setPortalClosed(false);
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
      if (err instanceof ApiError && (err.data as { code?: string } | undefined)?.code === "portal_not_open") {
        setPortalClosed(true);
        setReloadKey((k) => k + 1);
        return;
      }
      const isCaptcha = err instanceof ApiError && /captcha|verification/i.test(err.message);
      // One generic message for unknown or wrong details, so it never reveals which part was wrong.
      const msg = isCaptcha ? "The security check expired. Type the new letters, tick “Verify you are human”, and sign in again."
        : err instanceof ApiError && err.status === 401 ? "We could not find a registration with these details. Check your registration number and date of birth (DDMMYYYY), then try again."
        : err instanceof ApiError && err.status !== 0 && err.status < 500 ? err.message
        : "Could not sign in right now. Check your internet connection and try again.";
      if (isCaptcha) setErrors((x) => ({ ...x, captcha: msg }));
      setError(msg);
      setReloadKey((k) => k + 1);
    } finally {
      setBusy(false);
    }
  };

  if (!initialCheckDone) {
    return <main className="grid min-h-dvh place-items-center bg-[#f6f7fb] px-4"><p className="text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p></main>;
  }

  if (publicInfo && !publicInfo.candidate_login_open) {
    return <PortalNotOpenCard examTitle={publicInfo.exam?.title} onRecheck={checkPortalStatus} checking={checkingPortal} />;
  }

  return (
    <StreShell support={false} notices={false} wide candidatePortal>
      <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
        <div className="grid gap-0 lg:grid-cols-[1.18fr_0.82fr] lg:items-stretch">
          <div className="p-6 sm:p-9">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-[11px] font-bold uppercase tracking-[.16em] text-emerald-700"><Icon name="shield" size={13} />STRE Candidate Portal</span>
            <h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Sign in to your exam portal</h1>
            <p className="mt-1.5 text-sm text-slate-500">Enter your registration details to continue to your exam dashboard.</p>
            <form onSubmit={submit} noValidate className="mt-6 space-y-5">
              <div className="grid gap-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5">
                <label className={`block text-xs font-semibold text-slate-800 ${errors.registration_no ? "has-error" : ""}`}>Registration number<span className="text-red-500"> *</span>
                  <input className="input mt-1.5 bg-white uppercase" value={registrationNo} onChange={(e) => { setRegistrationNo(e.target.value); setErrors((x) => ({ ...x, registration_no: "" })); }} placeholder="e.g. STRE2026-000123" autoComplete="username" autoFocus />
                  {errors.registration_no && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.registration_no}</span>}
                </label>
                <label className={`block text-xs font-semibold text-slate-800 ${errors.password ? "has-error" : ""}`}>Password (date of birth, DDMMYYYY)<span className="text-red-500"> *</span>
                  <span className="block mt-1.5"><PasswordInput className="input bg-white" inputMode="numeric" maxLength={8} value={password} onChange={(e) => { setPassword(e.target.value.replace(/\D/g, "").slice(0, 8)); setErrors((x) => ({ ...x, password: "" })); }} placeholder="e.g. 15082010" autoComplete="current-password" /></span>
                  {errors.password && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.password}</span>}
                </label>
                <StreCaptcha value={captcha} onChange={(c) => { setCaptcha(c); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={reloadKey} error={errors.captcha} />
                <TurnstileWidget token={turnstileToken} onChange={(t) => { setTurnstileToken(t); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={reloadKey} />
              </div>
              {portalClosed && (
                <div role="status" className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                  <Icon name="clock" size={18} className="mt-0.5 shrink-0 text-amber-600" />
                  <div>
                    <p className="font-semibold">The exam portal isn&rsquo;t open yet</p>
                    <p className="mt-1 text-amber-800">The admin hasn&rsquo;t opened candidate login for this exam yet. Please check back closer to your exam date, or contact the STRE exam cell if you think this is a mistake.</p>
                  </div>
                </div>
              )}
              {error && <p role="alert" className="flex items-start gap-2 rounded-lg bg-red-50 p-3 text-sm text-red-700"><Icon name="shield" size={15} className="mt-0.5 shrink-0" />{error}</p>}
              <button type="submit" disabled={busy} className="btn-primary w-full !py-3 text-sm sm:w-auto sm:px-10">{busy ? <><Spinner className="mr-2" />Signing in…</> : "Sign in"}</button>
            </form>
            <div className="mt-5 flex flex-wrap gap-x-5 gap-y-1.5 border-t border-slate-100 pt-4 text-xs font-semibold">
              <Link href="/stre/candidate/forgot?mode=registration_no" className="text-emerald-700 hover:text-emerald-800">Forgot registration number?</Link>
              <Link href="/stre/candidate/forgot?mode=password" className="text-emerald-700 hover:text-emerald-800">Forgot password?</Link>
            </div>
            <p className="mt-3 text-xs text-slate-500">
              Need help accessing your exam? Contact the STRE exam cell and share your registration number.
            </p>
          </div>

          <div aria-labelledby="stre-candidate-login-intro-title" className="light-hero relative isolate overflow-hidden bg-[#0b1f17] p-6 text-white sm:p-9">
            <div aria-hidden="true" className="pointer-events-none absolute -right-14 -top-14 h-52 w-52 rounded-full bg-emerald-400/10 blur-3xl" />
            <span className="relative grid h-11 w-11 place-items-center rounded-xl bg-emerald-400/15 text-emerald-300"><Icon name="award" size={20} /></span>
            <h2 id="stre-candidate-login-intro-title" className="relative mt-4 text-xs font-semibold uppercase tracking-[.16em] text-emerald-300">What you can do here</h2>
            <ul className="relative mt-4 space-y-3 text-sm text-emerald-50">
              <li className="flex items-start gap-2.5"><span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-emerald-400/20 text-emerald-300"><Icon name="check" size={12} /></span>Follow the steps to access your assigned exam</li>
              <li className="flex items-start gap-2.5"><span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-emerald-400/20 text-emerald-300"><Icon name="ticket" size={12} /></span>Download your admit card</li>
              <li className="flex items-start gap-2.5"><span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-emerald-400/20 text-emerald-300"><Icon name="award" size={12} /></span>Take your online exam, if enrolled</li>
            </ul>
            <div className="relative mt-6 rounded-2xl border border-white/10 bg-white/[0.06] p-4 text-xs leading-5 text-emerald-100">
              <p className="font-semibold text-white">Password is your date of birth</p>
              <p className="mt-1">Enter it as 8 digits in <b>DDMMYYYY</b> format — e.g. 15 Aug 2010 is <b>15082010</b>.</p>
            </div>
            <div className="relative mt-5 flex items-center gap-2 text-[11px] text-emerald-200/70">
              <Icon name="shield" size={13} />Your session is secure and only used for this exam.
            </div>
          </div>
        </div>
      </section>
    </StreShell>
  );
}
