"use client";
import HeroArtwork from "@/components/HeroArtwork";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import { cleanPhone, isValidPhone } from "@/lib/validation";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import TurnstileWidget from "@/components/TurnstileWidget";
import StreCaptcha, { type CaptchaValue } from "@/components/StreCaptcha";
import StreShell from "@/components/StreShell";
import { useStreResultsOn } from "@/lib/streResults";
import ResultCard, { type StreResultData } from "@/components/StreResultCard";

export default function StreResultPage() {
  const [roll, setRoll] = useState("");
  const [mobile, setMobile] = useState("");
  const [captcha, setCaptcha] = useState<CaptchaValue>({ captcha_id: "", captcha: "" });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [captchaKey, setCaptchaKey] = useState(0);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<StreResultData | null>(null);
  const [notice, setNotice] = useState("");
  const { on: resultsOn, retry: retryResultsOn } = useStreResultsOn();

  useEffect(() => {
    const hashParams = new URLSearchParams(window.location.hash.slice(1));
    const legacyParams = new URLSearchParams(window.location.search);
    const token = hashParams.get("token") || legacyParams.get("token");
    if (!token) return;
    window.history.replaceState(null, "", "/stre/result");
    setBusy(true);
    api<StreResultData>("/stre/result/", { method: "POST", body: { token }, silent: true })
      .then(setResult)
      .catch((e) => setNotice(e instanceof ApiError ? e.message.replace(/^detail:\s*/, "") : "Could not load the result."))
      .finally(() => setBusy(false));
  }, []);

  const lookup = async (event: React.FormEvent) => {
    event.preventDefault();
    const e: Record<string, string> = {};
    if (!/^\d{6,12}$/.test(roll.trim())) e.roll_no = "Enter the roll number printed on your admit card.";
    if (!isValidPhone(mobile)) e.mobile = "Enter the 10-digit mobile number used while registering.";
    if (captcha.captcha.length !== 5) e.captcha = "Type the 5 characters shown in the image.";
    else if (!turnstileToken) e.captcha = "Please complete the verification check.";
    setErrors(e);
    if (Object.keys(e).length) return;
    setBusy(true);
    setNotice("");
    try {
      setResult(await api<StreResultData>("/stre/result/", { method: "POST", silent: true, body: { roll_no: roll.trim(), mobile: cleanPhone(mobile), ...captcha, turnstile_token: turnstileToken } }));
    } catch (err) {
      const msg = err instanceof ApiError ? err.message.replace(/^(detail|captcha):\s*/, "") : "Could not load the result.";
      setNotice(msg);
      toast.error(msg);
      setCaptchaKey((k) => k + 1);
    } finally {
      setBusy(false);
    }
  };

  return (
    <StreShell notices={false} wide={!result}>
      {!result && resultsOn === false ? (
        <section className="mx-auto max-w-lg overflow-hidden rounded-[28px] border border-slate-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
          <HeroArtwork file="15-stre-icon-results" />
          <h1 className="mt-4 text-xl font-semibold text-slate-900">Result not declared yet</h1>
          <p className="mt-2 text-sm text-slate-500">The result will appear here as soon as the exam cell announces it. You will also get an email.</p>
        </section>
      ) : !result && resultsOn === "error" ? (
        <section className="mx-auto max-w-lg rounded-[28px] border border-amber-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
          <h1 className="text-xl font-semibold text-slate-900">Could not reach the result service</h1>
          <p className="mt-2 text-sm text-slate-500">Please check your internet connection and try again.</p>
          <button type="button" className="btn-primary mt-5 w-full !py-3 sm:w-auto sm:px-10" onClick={retryResultsOn}>Try again</button>
        </section>
      ) : resultsOn === null ? (
        <p className="text-center text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p>
      ) : result ? (
        <div className="space-y-4">
          <ResultCard r={result} />
          <button type="button" className="btn-ghost w-full !py-3 sm:w-auto" onClick={() => { setResult(null); window.history.replaceState(null, "", "/stre/result"); }}><Icon name="arrow" size={15} className="mr-2 rotate-180" />Check another result</button>
        </div>
      ) : (
        <>
          <section className="illustrated-hero relative isolate mb-5 overflow-hidden rounded-[28px] bg-[#0e172a] px-5 py-7 text-white sm:px-8 sm:py-8">
            <HeroArtwork file="15-stre-icon-results" />
            <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-violet-500/30 blur-3xl" />
            <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-indigo-400/15 blur-3xl" />
            <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-violet-200">Student Talent Recognition Exam</p>
            <h1 className="relative mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Check Your Result</h1>
            <p className="relative mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Enter the roll number printed on your admit card and the mobile number used while registering.</p>
          </section>
          <div className="grid gap-5 lg:grid-cols-[minmax(0,0.82fr)_minmax(0,1.18fr)] lg:items-start">
            <aside aria-labelledby="stre-result-intro-title" className="rounded-[24px] border border-indigo-100 bg-gradient-to-br from-indigo-50 via-white to-violet-50 p-6 shadow-sm sm:p-7">
              <h2 id="stre-result-intro-title" className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">On this page</h2>
              <ul className="mt-4 space-y-2.5 text-sm text-slate-700">
                <li className="flex items-start gap-2"><Icon name="award" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Your marks &amp; rank</li>
                <li className="flex items-start gap-2"><Icon name="chart" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Percentile, where published</li>
                <li className="flex items-start gap-2"><Icon name="idcard" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Certificate download, if eligible</li>
              </ul>
            </aside>
            <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
              <div className="space-y-5 p-5 sm:p-8">
                <h2 className="text-lg font-semibold text-slate-900">Result Portal</h2>
                <form onSubmit={lookup} noValidate className="space-y-5">
                  <div className="grid gap-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:grid-cols-2 sm:p-5">
                    <label className={`block text-xs font-semibold text-slate-800 ${errors.roll_no ? "has-error" : ""}`}>Roll number<span className="text-red-500"> *</span>
                      <input className="input mt-1.5 bg-white font-mono" inputMode="numeric" maxLength={12} placeholder="e.g. 26000007" value={roll} onChange={(e) => { setRoll(e.target.value.replace(/\D/g, "")); setErrors((x) => ({ ...x, roll_no: "" })); }} />
                      {errors.roll_no && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.roll_no}</span>}
                    </label>
                    <label className={`block text-xs font-semibold text-slate-800 ${errors.mobile ? "has-error" : ""}`}>Mobile number<span className="text-red-500"> *</span>
                      <input className="input mt-1.5 bg-white" type="tel" inputMode="tel" maxLength={14} placeholder="9876543210" value={mobile} onChange={(e) => { setMobile(e.target.value); setErrors((x) => ({ ...x, mobile: "" })); }} />
                      {errors.mobile && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.mobile}</span>}
                    </label>
                    <div className="sm:col-span-2"><StreCaptcha value={captcha} onChange={(c) => { setCaptcha(c); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={captchaKey} error={errors.captcha} /></div>
                    <div className="sm:col-span-2"><TurnstileWidget token={turnstileToken} onChange={(t) => { setTurnstileToken(t); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={captchaKey} /></div>
                  </div>
                  {notice && <p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-900">{notice}</p>}
                  <button className="btn-primary w-full !py-3 text-sm sm:w-auto sm:px-10" disabled={busy}>{busy ? <><Spinner className="mr-2" />Checking…</> : "View result"}</button>
                </form>
              </div>
            </section>
          </div>
        </>
      )}
    </StreShell>
  );
}
