"use client";
import HeroArtwork from "@/components/HeroArtwork";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import type { StrePaymentInfo, StrePublicReg } from "@/lib/stre";
import { getStrePublicInfo } from "@/lib/strePublic";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StrePayment from "@/components/StrePayment";
import { downloadStrePdf } from "@/lib/streDownload";
import StreShell from "@/components/StreShell";
import TurnstileWidget from "@/components/TurnstileWidget";
import StreCaptcha, { type CaptchaValue } from "@/components/StreCaptcha";
import DateInput from "@/components/DateInput";

type RegistrationStatus = Pick<StrePublicReg, "access_token" | "status" | "status_label" | "registration_no" | "roll_no" | "full_name" | "date_of_birth" | "amount" | "payment_method" | "payment_reference" | "paid_at" | "payment_attempts" | "last_payment_status" | "last_payment_error" | "exam_mode">;

const PAYMENT_METHOD_LABELS: Record<string, string> = {
  phonepe: "Online · PhonePe",
  cashfree: "Online · Cashfree",
  razorpay: "Online · Razorpay",
  manual: "UPI / bank transfer",
  upi: "UPI",
  cash: "Cash",
  bank: "Bank transfer",
  cheque: "Cheque / DD",
  other: "Other",
  free: "No fee due",
};

export default function StreStatusPage() {
  const [regNo, setRegNo] = useState("");
  const [dob, setDob] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [captcha, setCaptcha] = useState<CaptchaValue>({ captcha_id: "", captcha: "" });
  const [turnstileToken, setTurnstileToken] = useState("");
  const [captchaKey, setCaptchaKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [reg, setReg] = useState<RegistrationStatus | null>(null);
  const [payment, setPayment] = useState<StrePaymentInfo | null>(null);
  const [paymentLoadError, setPaymentLoadError] = useState("");
  const [loadingToken, setLoadingToken] = useState(false);
  const [downloadingAdmitCard, setDownloadingAdmitCard] = useState(false);
  const [downloadingRegistration, setDownloadingRegistration] = useState(false);
  const [downloadingReceipt, setDownloadingReceipt] = useState(false);
  const [downloadingQuestionPaper, setDownloadingQuestionPaper] = useState(false);

  const loadPayment = useCallback(async () => {
    setPaymentLoadError("");
    try {
      setPayment((await getStrePublicInfo()).payment);
    } catch (error) {
      setPaymentLoadError(error instanceof ApiError && error.status === 429 ? error.message : "Could not load payment options.");
    }
  }, []);
  useEffect(() => { void loadPayment(); }, [loadPayment]);

  useEffect(() => {
    const hashParams = new URLSearchParams(window.location.hash.slice(1));
    const params = new URLSearchParams(window.location.search);
    const token = hashParams.get("token") || params.get("token");
    const cfOrder = params.get("order") || params.get("cf_order");
    if (token) {
      window.history.replaceState(null, "", "/stre/status");
      setLoadingToken(true);
      api<RegistrationStatus>("/stre/status/", { method: "POST", body: { token } })
        .then(async (data) => {
          // PhonePe / Cashfree / UPI app se wapas aaye: payment server se confirm karo
          if (cfOrder && data.status === "payment_pending") {
            try {
              const updated = await api<RegistrationStatus>("/stre/pay/verify/", { method: "POST", body: { token, order_id: cfOrder } });
              data = updated;
            } catch { /* api() shows why (e.g. still processing) */ }
          }
          setReg(data);
        })
        .catch(() => toast.error("This link is not valid. Search with your registration number instead."))
        .finally(() => setLoadingToken(false));
    }
  }, []);

  const lookup = async (event: React.FormEvent) => {
    event.preventDefault();
    const e: Record<string, string> = {};
    if (!/^[A-Z0-9]+-\d{6}$/.test(regNo.trim().toUpperCase())) e.registration_no = "Enter the registration number from your email, e.g. STRE2027-000123.";
    if (!dob) e.date_of_birth = "Enter the date of birth given while registering.";
    if (captcha.captcha.length !== 5) e.captcha = "Type the 5 characters shown in the image.";
    else if (!turnstileToken) e.captcha = "Please complete the verification check.";
    setErrors(e);
    if (Object.keys(e).length) { toast.error("Please check the highlighted fields."); return; }
    setBusy(true);
    try {
      const data = await api<RegistrationStatus>("/stre/status/", { method: "POST", body: { registration_no: regNo.trim().toUpperCase(), date_of_birth: dob, ...captcha, turnstile_token: turnstileToken }, silent: true });
      setReg(data);
      window.history.replaceState(null, "", `/stre/status#token=${encodeURIComponent(data.access_token)}`);
    } catch (err) {
      const msg = err instanceof ApiError ? err.message.replace(/^captcha:s*/, "") : "Could not find the registration.";
      if (err instanceof ApiError && /captcha/i.test(err.message)) setErrors((x) => ({ ...x, captcha: msg }));
      toast.error(msg);
      setCaptchaKey((k) => k + 1); // har koshish ke baad naya captcha
    } finally {
      setBusy(false);
    }
  };

  const downloadPdf = downloadStrePdf;

  const downloadQuestionPaper = async () => {
    if (!reg || downloadingQuestionPaper) return;
    setDownloadingQuestionPaper(true);
    try {
      await downloadPdf(
        "/api/v1/stre/question-paper/download/",
        reg.access_token,
        "STRE-Question-Paper.pdf",
        "The question paper is not available yet. Please try again later.",
      );
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "The question paper is not available yet. Please try again later.");
    } finally {
      setDownloadingQuestionPaper(false);
    }
  };

  const downloadAdmitCard = async () => {
    if (!reg || downloadingAdmitCard) return;
    setDownloadingAdmitCard(true);
    try {
      await downloadPdf(
        "/api/v1/stre/admit-card/download/",
        reg.access_token,
        "STRE-Admit-Card.pdf",
        "Could not download the admit card. Please try again.",
      );
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not download the admit card. Please try again.");
    } finally {
      setDownloadingAdmitCard(false);
    }
  };

  const downloadRegistration = async () => {
    if (!reg || downloadingRegistration) return;
    setDownloadingRegistration(true);
    try {
      await downloadPdf(
        "/api/v1/stre/registration/download/",
        reg.access_token,
        "STRE-Registration.pdf",
        "Could not download the registration PDF. Please try again.",
      );
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not download the registration PDF. Please try again.");
    } finally {
      setDownloadingRegistration(false);
    }
  };

  const downloadReceipt = async () => {
    if (!reg || downloadingReceipt) return;
    setDownloadingReceipt(true);
    try {
      await downloadPdf(
        "/api/v1/stre/receipt/download/",
        reg.access_token,
        `STRE-Fee-Receipt-${reg.registration_no}.pdf`,
        "Could not download the fee receipt. Please try again.",
      );
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not download the fee receipt. Please try again.");
    } finally {
      setDownloadingReceipt(false);
    }
  };

  return (
    <StreShell support={false} notices={false} wide>
      <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
        <div className="illustrated-hero relative isolate overflow-hidden bg-gradient-to-br from-[#171231] via-[#241b45] to-[#1a1033] px-5 py-9 text-white sm:px-8 sm:py-11">
          <HeroArtwork file="13-stre-icon-check-status" />
          <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-violet-500/25 blur-3xl" />
          <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-violet-200">Student Talent Recognition Exam</p>
          <h1 className="relative mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Track your STRE registration</h1>
          <p className="relative mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Check your status, payment confirmation, and admit-card updates using your registration number and date of birth.</p>
          <Link href="/stre" className="relative mt-5 inline-flex min-h-10 items-center gap-2 text-sm font-semibold text-violet-200 transition hover:text-white">
            Go to STRE registration<Icon name="arrow" size={15} />
          </Link>
        </div>
        <div className="grid gap-5 p-5 sm:p-8 lg:grid-cols-[minmax(0,0.82fr)_minmax(0,1.18fr)] lg:items-stretch">
          <aside aria-labelledby="stre-status-intro-title" className="flex flex-col gap-5 rounded-[24px] border border-indigo-100 bg-gradient-to-br from-indigo-50 via-white to-violet-50 p-5 sm:p-6">
            <div>
              <h2 id="stre-status-intro-title" className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">You will need</h2>
              <ol className="mt-4 space-y-3">
                <li className="flex gap-3 rounded-2xl border border-indigo-100 bg-white p-3.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-indigo-600 text-sm font-bold text-white">1</span>
                  <span className="min-w-0"><span className="block text-sm font-semibold text-slate-900">Registration number</span><span className="block text-xs leading-5 text-slate-500">Emailed to you after registering, like <span className="font-mono font-semibold text-indigo-700">STRE2027-000123</span></span></span>
                </li>
                <li className="flex gap-3 rounded-2xl border border-indigo-100 bg-white p-3.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-indigo-600 text-sm font-bold text-white">2</span>
                  <span><span className="block text-sm font-semibold text-slate-900">Date of birth</span><span className="block text-xs leading-5 text-slate-500">Same as given in the registration form.</span></span>
                </li>
              </ol>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">You will see</h3>
              <ul className="mt-3 space-y-2.5 text-sm text-slate-700">
                <li className="flex items-start gap-2"><Icon name="check" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Registration status</li>
                <li className="flex items-start gap-2"><Icon name="wallet" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Payment confirmation</li>
                <li className="flex items-start gap-2"><Icon name="ticket" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Admit card, once issued</li>
              </ul>
            </div>
            <div className="mt-auto rounded-2xl border border-amber-100 bg-amber-50/70 p-3.5 text-xs leading-5 text-amber-900">
              <p className="font-semibold">Can&apos;t find your registration number?</p>
              <p className="mt-0.5">Check the confirmation email from Oshitech STRE, or contact your school office.</p>
            </div>
          </aside>
          <div className="pt-1 lg:pl-2">
          <h2 className="text-lg font-semibold text-slate-900">Registration status</h2>
          {loadingToken && <p className="mt-4 text-sm text-slate-500"><Spinner className="mr-2" />Loading your registration…</p>}
          {!reg && !loadingToken && (
            <form onSubmit={lookup} noValidate className="mt-5 space-y-5">
              <div className="grid gap-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:grid-cols-2 sm:p-5">
                <label className={`block text-xs font-semibold text-slate-800 ${errors.registration_no ? "has-error" : ""}`}>Registration number<span className="text-red-500"> *</span>
                  <input className="input mt-1.5 bg-white uppercase" placeholder="STRE2027-000123" value={regNo} onChange={(e) => { setRegNo(e.target.value); setErrors((x) => ({ ...x, registration_no: "" })); }} />
                  {errors.registration_no && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.registration_no}</span>}
                </label>
                <label className={`block text-xs font-semibold text-slate-800 ${errors.date_of_birth ? "has-error" : ""}`}>Date of birth<span className="text-red-500"> *</span>
                  <DateInput className="input mt-1.5 bg-white" value={dob} onChange={(iso) => { setDob(iso); setErrors((x) => ({ ...x, date_of_birth: "" })); }} invalid={!!errors.date_of_birth} />
                  {errors.date_of_birth && <span role="alert" className="field-error mt-1 block text-[11px] font-medium">{errors.date_of_birth}</span>}
                </label>
                <div className="sm:col-span-2"><StreCaptcha value={captcha} onChange={(c) => { setCaptcha(c); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={captchaKey} error={errors.captcha} /></div>
                <div className="sm:col-span-2"><TurnstileWidget token={turnstileToken} onChange={(t) => { setTurnstileToken(t); setErrors((x) => ({ ...x, captcha: "" })); }} reloadKey={captchaKey} /></div>
              </div>
              <button className="btn-primary w-full !py-3 text-sm sm:w-auto sm:px-10" disabled={busy}>{busy ? <Spinner /> : "Check status"}</button>
            </form>
          )}

          {reg && (
            <div className="mt-5 space-y-5">
              <dl className="grid gap-3 rounded-2xl border border-indigo-100 bg-indigo-50/60 p-4 text-sm sm:grid-cols-3">
                <div><dt className="text-xs font-medium text-slate-500">Candidate name</dt><dd className="mt-1 font-semibold text-slate-950">{reg.full_name}</dd></div>
                <div><dt className="text-xs font-medium text-slate-500">Registration number</dt><dd className="mt-1 break-all font-semibold text-slate-950">{reg.registration_no}</dd></div>
                <div><dt className="text-xs font-medium text-slate-500">Date of birth</dt><dd className="mt-1 font-semibold text-slate-950">{reg.date_of_birth ? new Date(`${reg.date_of_birth}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "—"}</dd></div>
              </dl>
              {reg.status === "paid" || reg.status === "admit_card_issued" ? (
                <div role="status" aria-live="polite" className="flex items-start gap-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-emerald-950">
                  <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-emerald-600 text-white"><Icon name="check" size={22} strokeWidth={2.2} /></span>
                  <div className="min-w-0">
                    <h2 className="text-lg font-semibold">Registration confirmed</h2>
                    <p className="mt-1 text-sm leading-6 text-emerald-900">
                      {Number(reg.amount) > 0
                        ? "Your payment has been received and verified. Your STRE registration is confirmed."
                        : "Your STRE registration is confirmed. No payment is due for this exam."}
                    </p>
                    <dl className="mt-4 grid gap-3 border-t border-emerald-200 pt-4 text-sm sm:grid-cols-2">
                      <div>
                        <dt className="text-xs font-medium text-emerald-800">Receipt number</dt>
                        <dd className="mt-1 font-mono font-semibold text-emerald-950">RCP-{reg.registration_no}</dd>
                      </div>
                      <div>
                        <dt className="text-xs font-medium text-emerald-800">Registration number</dt>
                        <dd className="mt-1 font-semibold text-emerald-950">{reg.registration_no}</dd>
                      </div>
                      {reg.roll_no && (
                        <div>
                          <dt className="text-xs font-medium text-emerald-800">Roll number</dt>
                          <dd className="mt-1 font-mono font-semibold text-emerald-950">{reg.roll_no}</dd>
                        </div>
                      )}
                      <div>
                        <dt className="text-xs font-medium text-emerald-800">Payment amount</dt>
                        <dd className="mt-1 font-semibold text-emerald-950">
                          {Number(reg.amount) > 0 ? `₹${Number(reg.amount).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : "No fee due"}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs font-medium text-emerald-800">Payment method</dt>
                        <dd className="mt-1 font-semibold text-emerald-950">
                          {Number(reg.amount) <= 0 ? "No fee due" : (PAYMENT_METHOD_LABELS[(reg.payment_method || "").toLowerCase()] || reg.payment_method || "Online")}
                        </dd>
                      </div>
                      {reg.paid_at && (
                        <div>
                          <dt className="text-xs font-medium text-emerald-800">Paid on</dt>
                          <dd className="mt-1 font-semibold text-emerald-950">
                            {new Date(reg.paid_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" })} IST
                          </dd>
                        </div>
                      )}
                      {reg.payment_reference && (
                        <div className="sm:col-span-2">
                          <dt className="text-xs font-medium text-emerald-800">Payment reference / transaction ID</dt>
                          <dd className="mt-1 break-all font-mono font-semibold text-emerald-950">{reg.payment_reference}</dd>
                        </div>
                      )}
                    </dl>
                    <div className="mt-4 flex flex-wrap gap-2">
                      <button type="button" onClick={() => void downloadReceipt()} disabled={downloadingReceipt} className="btn-primary !py-2.5 text-sm">
                        {downloadingReceipt ? <><Spinner className="mr-2" />Downloading…</> : <><Icon name="download" size={16} className="mr-2" />Download payment slip / receipt (PDF)</>}
                      </button>
                    </div>
                    <p className="mt-3 text-sm leading-6 text-emerald-800">
                      {reg.status === "admit_card_issued"
                        ? "Your admit card is ready to download below."
                        : "The exam cell will issue your admit card when it is ready. Check this page for updates."}
                    </p>
                  </div>
                </div>
              ) : (
                <p className="text-center text-base font-semibold text-slate-900">Your form is {reg.status_label}.</p>
              )}
              <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
                {(reg.status === "paid" || reg.status === "admit_card_issued") && reg.exam_mode === "online" && (
                  <a href={`/stre/exam#token=${encodeURIComponent(reg.access_token)}`} className="btn-primary w-full !py-3 sm:w-auto">
                    <Icon name="ticket" size={16} className="mr-2" />Start exam
                  </a>
                )}
                {reg.status !== "cancelled" && (
                  <button type="button" onClick={() => void downloadRegistration()} disabled={downloadingRegistration} className="btn-primary w-full !py-3 sm:w-auto">
                    {downloadingRegistration ? <><Spinner className="mr-2" />Downloading…</> : <><Icon name="ticket" size={16} className="mr-2" />Download registration PDF</>}
                  </button>
                )}
                {(reg.status === "paid" || reg.status === "admit_card_issued") && reg.exam_mode !== "online" && (
                  <button type="button" onClick={() => void downloadQuestionPaper()} disabled={downloadingQuestionPaper} className="btn-ghost w-full !py-3 sm:w-auto">
                    {downloadingQuestionPaper ? <><Spinner className="mr-2" />Downloading…</> : <><Icon name="ticket" size={16} className="mr-2" />Download question paper (study copy)</>}
                  </button>
                )}
                {reg.status === "admit_card_issued" && (
                  <button type="button" onClick={() => void downloadAdmitCard()} disabled={downloadingAdmitCard} className="btn-ghost w-full !py-3 sm:w-auto">
                    {downloadingAdmitCard ? <><Spinner className="mr-2" />Downloading…</> : <><Icon name="ticket" size={16} className="mr-2" />Download admit card</>}
                  </button>
                )}
                <button type="button" className="btn-ghost w-full !py-3 sm:w-auto" onClick={() => { setReg(null); window.history.replaceState(null, "", "/stre/status"); }}><Icon name="arrow" size={15} className="mr-2 rotate-180" />Check another registration</button>
              </div>
              {reg.status !== "cancelled" && <p className="rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3 text-sm text-slate-700">Exam mode: <b className="text-slate-900">{reg.exam_mode === "online" ? "Online" : "At the exam centre (offline)"}</b><span className="mt-0.5 block text-xs text-slate-500">To change the exam mode, contact the STRE exam cell.</span></p>}
              {paymentLoadError && (reg.status === "payment_submitted" || reg.status === "payment_pending") && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700"><p role="alert">{paymentLoadError}</p><button type="button" className="btn-ghost mt-2" onClick={() => void loadPayment()}>Retry loading payment options</button></div>}
              {payment && (reg.status === "payment_submitted" || reg.status === "payment_pending") && (
                <StrePayment reg={reg} payment={payment} onUpdate={setReg} />
              )}
            </div>
          )}
          </div>
        </div>
      </section>
    </StreShell>
  );
}
