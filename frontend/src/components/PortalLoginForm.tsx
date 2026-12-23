"use client";
import Link from "next/link";
import LogoutReasonBanner from "@/components/LogoutReasonBanner";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useAuth, type AdminOtpChallenge } from "@/lib/auth";
import { ApiError, api } from "@/lib/api";
import type { PortalInfo } from "@/lib/portals";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import PasswordInput from "@/components/PasswordInput";
import TurnstileWidget from "@/components/TurnstileWidget";
import { toast } from "@/lib/toast";

type CaptchaChallenge = { id: string; svg: string };

const PORTAL_ART: Record<string, string> = {
  "school-admin": "01-login-school-admin", accounts: "02-login-accounts", "super-admin": "03-login-super-admin", teacher: "04-login-teacher",
  student: "05-login-student", parent: "06-login-parent", "stre-admin": "07-login-stre-admin", "exam-controller": "08-login-exam-controller",
};

export default function PortalLoginForm({ portal }: { portal: PortalInfo }) {
  const { user, loading, login, verifyAdminOtp } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [captchaChallenge, setCaptchaChallenge] = useState<CaptchaChallenge | null>(null);
  const [captchaLoading, setCaptchaLoading] = useState(true);
  const [turnstileToken, setTurnstileToken] = useState("");
  const [turnstileKey, setTurnstileKey] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [authenticatorCode, setAuthenticatorCode] = useState("");
  const [otp, setOtp] = useState<AdminOtpChallenge | null>(null);
  const [otpCode, setOtpCode] = useState("");
  const [otpInfo, setOtpInfo] = useState("");
  const [resendIn, setResendIn] = useState(0);
  const accountIssuer = portal.slug === "super-admin"
    ? "platform administrator"
    : portal.slug === "school-admin"
      ? "platform Super Admin"
      : "school administrator";

  const refreshCaptcha = useCallback(async () => {
    setCaptchaLoading(true);
    setCaptchaAnswer("");
    try {
      setCaptchaChallenge(await api<CaptchaChallenge>("/auth/captcha/", { silent: true }));
    } catch {
      setCaptchaChallenge(null);
    } finally {
      setCaptchaLoading(false);
    }
  }, []);

  useEffect(() => {
    toast.clear();
    void refreshCaptcha();
  }, [refreshCaptcha]);

  useEffect(() => {
    if (!loading && user && portal.roles.includes(user.role)) router.replace(user.role === "parent" ? "/parent-dashboard" : "/dashboard");
  }, [loading, user, router, portal.roles]);

  useEffect(() => {
    if (resendIn <= 0) return;
    const timer = window.setTimeout(() => setResendIn((value) => value - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [resendIn]);

  const backToPassword = (message = "") => {
    setOtp(null);
    setOtpCode("");
    setOtpInfo("");
    setError(message);
    setTurnstileToken("");
    setTurnstileKey((k) => k + 1);
    void refreshCaptcha();
  };

  const submitOtp = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!otp || busy) return;
    if (otpCode.length !== 6) { setError("Enter the 6-digit code from your email."); return; }
    setBusy(true);
    setError("");
    try {
      await verifyAdminOtp(otp.challenge_id, otpCode, portal.roles);
    } catch (otpError: unknown) {
      const code = otpError instanceof ApiError ? (otpError.data as { code?: string } | undefined)?.code : undefined;
      const message = otpError instanceof Error && otpError.message.trim() ? otpError.message : "That code didn't work. Try again.";
      setBusy(false);
      setOtpCode("");
      if (code === "admin_otp_expired") backToPassword(message);
      else setError(message);
    }
  };

  const resendOtp = async () => {
    if (!otp || resendIn > 0) return;
    setError("");
    try {
      const r = await api<{ detail: string; resend_after: number }>("/auth/login/resend-otp/", { method: "POST", body: { challenge_id: otp.challenge_id }, silent: true });
      setOtpInfo(r.detail);
      setResendIn(r.resend_after);
    } catch (resendError: unknown) {
      const code = resendError instanceof ApiError ? (resendError.data as { code?: string } | undefined)?.code : undefined;
      const message = resendError instanceof Error ? resendError.message : "Could not send a new code.";
      if (code === "admin_otp_expired") backToPassword(message);
      else setError(message);
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy || captchaLoading) return;
    if (!captchaChallenge || captchaAnswer.trim().length !== 5 || !turnstileToken) {
      setError("Complete the security check before signing in.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await login(email, password, portal.roles, {
        captcha_id: captchaChallenge.id, captcha: captchaAnswer.trim(), turnstile_token: turnstileToken,
        ...(authenticatorCode.trim() ? { authenticator_code: authenticatorCode.trim() } : {}),
      });
      if (result && typeof result === "object" && "code" in result && result.code === "admin_email_otp_required") {
        setOtp(result);
        setOtpCode("");
        setOtpInfo(result.detail);
        setResendIn(result.resend_after);
        setBusy(false);
        return;
      }
      // Updating the authenticated user triggers the redirect effect above.
    } catch (loginError: unknown) {
      setError(
        loginError instanceof Error && loginError.message.trim()
          ? loginError.message
          : "Unable to sign in. Check your credentials or contact your administrator."
      );
      setBusy(false);
      setTurnstileToken("");
      setTurnstileKey((k) => k + 1);
      void refreshCaptcha();
    }
  };

  return <main className="auth-page grid min-h-[100dvh] content-start bg-white lg:h-[100dvh] lg:content-stretch lg:grid-cols-[1.05fr_.95fr] lg:overflow-hidden">
    <section className="portal-login-visual relative isolate hidden overflow-hidden bg-[#172238] px-10 py-12 text-white lg:flex lg:flex-col lg:justify-between xl:px-16">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 z-0 bg-cover" style={{ backgroundImage: `url(${portal.photo})`, backgroundPosition: portal.slug === "parent" ? "63% center" : "center" }} />
      <div aria-hidden="true" className="portal-login-visual__shade pointer-events-none absolute inset-0 z-10" />
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 z-10">
        <div className="absolute -right-36 top-20 h-[440px] w-[440px] rounded-full border border-white/[0.08]" /><div className="absolute -right-20 top-36 h-[320px] w-[320px] rounded-full border border-white/[0.08]" /><div className="absolute -bottom-32 -left-20 h-[430px] w-[430px] rounded-full bg-indigo-500/20 blur-3xl" />
      </div>
      <Link href="/" className="relative z-20 flex items-center gap-3"><img src="/logo-oshitech-96.png" alt="Oshitech" className="h-11 w-11 shrink-0 rounded-full bg-white object-contain shadow-md" /><span><span className="block text-sm font-semibold tracking-wide">Oshitech</span><span className="text-[10px] uppercase tracking-[0.2em] text-slate-400">Education ERP</span></span></Link>
      <div className="relative z-20 max-w-xl py-12"><div className="mb-5 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-3 py-1.5 text-xs text-indigo-100"><span className="h-2 w-2 rounded-full bg-emerald-400" />Role based access</div><h1 className="text-4xl font-semibold leading-tight tracking-tight xl:text-5xl">{portal.title}, built around your work.</h1><p className="mt-5 max-w-lg text-base leading-7 text-slate-300">{portal.subtitle}. Sign in with the account created for you by your {accountIssuer}.</p></div>
      <div className="relative z-20 flex items-center justify-between text-xs text-slate-500"><span>Secure access for your education team</span><span>Oshitech ERP</span></div>
    </section>
    <section className="auth-content relative isolate flex items-start justify-center overflow-hidden px-4 pb-24 pt-4 sm:px-10 sm:pt-8 lg:h-[100dvh] lg:items-start lg:overflow-y-auto lg:py-5">{PORTAL_ART[portal.slug] && <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10 flex items-center justify-center"><img src={`/oshitech/${PORTAL_ART[portal.slug]}-light.svg`} alt="" width={640} height={440} className="art-light w-[240px] opacity-[.12] sm:w-[300px]" /><img src={`/oshitech/${PORTAL_ART[portal.slug]}-dark.svg`} alt="" width={640} height={440} className="art-dark w-[240px] opacity-[.16] sm:w-[300px]" /></div>}<div className="w-full max-w-[410px] animate-rise-in lg:my-auto">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-2 sm:mb-7 lg:mb-4"><Link href="/" className="flex items-center gap-2.5 lg:hidden"><img src="/logo-oshitech-96.png" alt="Oshitech" className="h-10 w-10 shrink-0 rounded-full bg-white object-contain" /><span className="font-semibold text-slate-900">Oshitech <span className="font-normal text-slate-400">ERP</span></span></Link><div className="ml-auto flex flex-wrap items-center justify-end gap-2"><Link href="/" className="inline-flex min-h-10 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 sm:px-3.5 sm:text-sm"><Icon name="home" size={15} />Home</Link><Link href="/login" className="inline-flex min-h-10 items-center justify-center gap-2 whitespace-nowrap rounded-xl border border-indigo-100 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-700 shadow-sm transition hover:border-indigo-200 hover:bg-indigo-100 sm:px-4 sm:text-sm"><Icon name="users" size={16} />Switch portal<Icon name="arrow" size={14} /></Link></div></div>
      <LogoutReasonBanner />
      {user && !portal.roles.includes(user.role) && <div role="status" className="mb-6 rounded-xl border border-indigo-100 bg-indigo-50 px-4 py-3 text-xs leading-5 text-indigo-800">An account is already signed in. Signing in here will switch to this portal.</div>}
      <div className="mb-6 sm:mb-8 lg:mb-5"><p className="text-xs font-semibold uppercase tracking-[0.17em] text-indigo-600">{portal.title}</p><h2 className="mt-2 text-2xl sm:text-3xl font-semibold tracking-tight text-slate-900">Sign in to continue</h2><p className="mt-2 text-sm leading-6 text-slate-500">Use the email and password provided by your {accountIssuer}.</p></div>
      {otp ? <form onSubmit={submitOtp} className="admin-otp-step space-y-5">
        <div className="flex items-start gap-3 rounded-2xl border border-indigo-100 bg-indigo-50/70 p-4">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-indigo-600 text-white"><Icon name="shield" size={18} /></span>
          <div className="min-w-0"><p className="text-sm font-semibold text-slate-900">Two-step verification</p><p className="mt-0.5 text-xs leading-5 text-slate-600">{otpInfo || otp.detail} The code is valid for {Math.round(otp.expires_in / 60)} minutes.</p></div>
        </div>
        <label className="block text-sm"><span className="mb-2 block font-medium text-slate-700">6-digit code from your email</span>
          <input className="input !py-3 text-center font-mono text-2xl tracking-[.5em]" autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required value={otpCode} onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))} placeholder="••••••" aria-label="Six digit sign-in code" />
        </label>
        {error && <div role="alert" className="rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
        <button className="btn-primary inline-flex w-full items-center justify-center !py-3" disabled={busy || otpCode.length !== 6}>{busy ? <><Spinner className="mr-2" />Verifying…</> : "Verify and sign in"}<Icon name="arrow" className="ml-2" size={16} /></button>
        <div className="flex items-center justify-between gap-3 text-xs">
          <button type="button" onClick={() => backToPassword()} className="font-semibold text-slate-600 hover:text-slate-900">← Use a different account</button>
          <button type="button" onClick={() => void resendOtp()} disabled={resendIn > 0} className="font-semibold text-indigo-600 hover:text-indigo-800 disabled:text-slate-400">{resendIn > 0 ? `Resend code in ${resendIn}s` : "Resend code"}</button>
        </div>
        <p className="text-[11px] leading-5 text-slate-500">Didn&apos;t get it? Check spam or promotions. Never share this code with anyone.</p>
      </form> : <form onSubmit={submit} className="space-y-5 lg:space-y-3.5"><label className="block text-sm"><span className="mb-2 block font-medium text-slate-700">Email address</span><input className="input !py-3 lg:[@media(max-height:820px)]:!py-2.5" type="email" required autoComplete="username" suppressHydrationWarning placeholder={portal.emailPlaceholder} value={email} onChange={(e) => setEmail(e.target.value)} /></label><label className="block text-sm"><span className="mb-2 flex items-center justify-between gap-2 font-medium text-slate-700">Password<Link href={`/forgot-password?portal=${portal.slug}`} className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 hover:underline">Forgot password?</Link></span><PasswordInput className="input !py-3" required autoComplete="current-password" placeholder="Enter your password" value={password} onChange={(e) => setPassword(e.target.value)} /></label><fieldset className="rounded-xl border border-slate-200 p-4"><legend className="px-1 text-sm font-semibold text-slate-700">Security check</legend><div className="flex items-center gap-3"><div className="grid h-[52px] w-[166px] shrink-0 place-items-center overflow-hidden rounded-lg border border-slate-200 bg-violet-50">{captchaChallenge ? <img src={`data:image/svg+xml,${encodeURIComponent(captchaChallenge.svg)}`} alt="Five character security code" className="h-full w-full object-cover" /> : <span className="text-xs text-slate-500">{captchaLoading ? "Loading check…" : "Check unavailable"}</span>}</div><button type="button" onClick={() => void refreshCaptcha()} disabled={captchaLoading} aria-label="Get a new security code" className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-50">↻</button><label className="min-w-0 flex-1 text-xs"><span className="sr-only">Enter the five character security code</span><input className="input !py-2.5 uppercase" autoComplete="off" inputMode="text" maxLength={5} required value={captchaAnswer} onChange={(e) => setCaptchaAnswer(e.target.value.toUpperCase())} placeholder="Enter code" aria-label="Enter the five character security code" /></label></div><p className="mt-2 text-[11px] leading-5 text-slate-500">{!captchaLoading && !captchaChallenge ? "Couldn't load the security check — tap ↻ to retry, or refresh the page." : "Enter the five characters shown. The check expires after a few minutes."}</p></fieldset>{portal.roles.some((role) => role === "school_admin" || role === "super_admin") && <label className="block text-sm">Authenticator or recovery code<input className="input !py-3 lg:[@media(max-height:820px)]:!py-2.5" value={authenticatorCode} onChange={(event) => setAuthenticatorCode(event.target.value)} autoComplete="one-time-code" maxLength={16} /><span className="mt-1 block text-xs text-slate-500 lg:[@media(max-height:820px)]:hidden">Enter a code if you enabled two-factor authentication.</span></label>}<TurnstileWidget token={turnstileToken} onChange={setTurnstileToken} reloadKey={turnstileKey} />{error && <div className="rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}<button className="btn-primary inline-flex w-full items-center justify-center !py-3" disabled={busy || captchaLoading || !captchaChallenge}>{busy ? <><Spinner className="mr-2" />Signing in…</> : `Sign in to ${portal.title.toLowerCase()}`}<Icon name="arrow" className="ml-2" size={16} /></button></form>}
      {portal.slug === "stre-admin" ? <Link href="/stre" className="stre-promo mt-7 lg:mt-4 flex items-center gap-3 rounded-xl border border-violet-200 bg-violet-50 p-4 transition hover:border-violet-300"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-violet-600 text-white"><Icon name="award" size={18} /></span><span className="min-w-0 flex-1"><span className="block text-xs font-semibold text-slate-900">Student? Register for STRE</span><span className="mt-0.5 block text-[11px] leading-5 text-slate-500">This sign-in is for the exam cell. Students register here.</span></span><Icon name="arrow" size={15} className="shrink-0 text-violet-600" /></Link> : portal.slug === "student" || portal.slug === "teacher" ? <div className="mt-7 flex flex-col gap-3 rounded-xl bg-slate-50 p-4 sm:flex-row sm:items-center sm:justify-between"><p className="text-xs leading-5 text-slate-500">{portal.slug === "student" ? "New to this school? Student registration needs school admin approval." : "New to this school? Your application needs school admin approval."}</p><Link href={`/register/${portal.slug}`} className="inline-flex min-h-10 shrink-0 items-center justify-center gap-2 rounded-lg border border-indigo-200 bg-white px-4 py-2 text-xs font-semibold text-indigo-700 shadow-sm transition hover:bg-indigo-50"><Icon name="userPlus" size={15} />{portal.slug === "student" ? "Student registration" : "Teacher application"}<Icon name="arrow" size={13} /></Link></div> : <div className="mt-7 flex items-start gap-3 rounded-xl bg-slate-50 p-4"><span className="mt-0.5 text-indigo-600">i</span><p className="text-xs leading-5 text-slate-500">{portal.slug === "super-admin" ? "Super Admin access is reserved for platform operators. Contact the platform owner if you need access." : portal.slug === "school-admin" ? "School Admin accounts are created by a Super Admin when a school is set up. Contact your platform administrator for access." : portal.slug === "parent" ? "Parent accounts are created and linked by your School Admin. Contact your school office for access." : "Exam Controller accounts are created by your School Admin. Contact your school office for access."}</p></div>}<Link href="/support" className="mt-5 inline-flex items-center gap-2 text-xs font-semibold text-indigo-600 hover:text-indigo-800"><Icon name="ticket" size={14} />Unable to sign in? Report a problem</Link><p className="mt-6 text-center text-xs text-slate-400 lg:[@media(max-height:820px)]:hidden">Protected school access · Oshitech Education ERP</p>
    </div></section>
  </main>;
}
