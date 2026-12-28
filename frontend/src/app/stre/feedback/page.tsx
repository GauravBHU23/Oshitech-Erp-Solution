"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import SiteHeader from "@/components/SiteHeader";
import MarketingFooter from "@/components/MarketingFooter";

function StarPicker({ value, onChange, label }: { value: number; onChange: (v: number) => void; label: string }) {
  return (
    <div>
      <p className="text-sm font-medium text-slate-800">{label}</p>
      <div className="mt-2 flex gap-1.5">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            onClick={() => onChange(n)}
            aria-label={`${n} star${n === 1 ? "" : "s"}`}
            className={`rounded-lg p-1 transition ${n <= value ? "text-amber-500" : "text-slate-300 hover:text-amber-300"}`}
          >
            <Icon name="star" size={28} strokeWidth={1.5} className={n <= value ? "fill-current" : ""} />
          </button>
        ))}
      </div>
    </div>
  );
}

export default function StreFeedbackPage() {
  const [token, setToken] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [alreadySubmitted, setAlreadySubmitted] = useState(false);
  const [rating, setRating] = useState(0);
  const [designRating, setDesignRating] = useState(0);
  const [comments, setComments] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const [invalid, setInvalid] = useState(false);

  useEffect(() => {
    const hashParams = new URLSearchParams(window.location.hash.slice(1));
    const t = hashParams.get("token");
    if (!t) { setError("This feedback link is missing a token. Open it from the email you received."); setLoading(false); return; }
    setToken(t);
  }, []);

  useEffect(() => {
    if (!token) return;
    (async () => {
      try {
        const data = await api<{ already_submitted: boolean }>(`/stre/exam/feedback/?token=${encodeURIComponent(token)}`, { silent: true });
        setAlreadySubmitted(data.already_submitted);
      } catch (err) {
        // A link whose registration was removed (or a mistyped link): show a clear message, not the form.
        if (err instanceof ApiError && err.status === 404) {
          setInvalid(true);
          setError("This feedback link is no longer valid. The registration it belongs to is not available any more. If you think this is a mistake, contact the STRE exam cell.");
        } else {
          setError(err instanceof ApiError ? err.message : "Could not load this feedback form.");
        }
      } finally {
        setLoading(false);
      }
    })();
  }, [token]);

  const submit = async () => {
    if (rating === 0 || designRating === 0) { setError("Please rate both the overall experience and the design."); return; }
    setSubmitting(true);
    setError("");
    try {
      await api("/stre/exam/feedback/", { method: "POST", body: { token, rating, design_rating: designRating, comments } });
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit your feedback. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <><SiteHeader /><main className="grid min-h-[70vh] place-items-center bg-[#f6f7fb] px-4"><p className="text-sm text-slate-500"><Spinner className="mr-2" />Loading…</p></main><MarketingFooter /></>;
  }

  if (error && (!token || invalid)) {
    return (
      <><SiteHeader /><main className="grid min-h-[70vh] place-items-center bg-[#f6f7fb] p-4 sm:p-6">
        <div className="w-full max-w-md overflow-hidden rounded-[28px] border border-red-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-red-100 text-red-600"><Icon name="close" size={22} strokeWidth={2.2} /></span>
          <h1 className="mt-4 text-lg font-semibold text-slate-900">Link not valid</h1>
          <p className="mt-2 text-sm leading-6 text-slate-600">{error}</p>
          <Link href="/stre" className="btn-primary mt-5 inline-flex w-full sm:w-auto">Go to the STRE exam page</Link>
        </div>
      </main><MarketingFooter /></>
    );
  }

  if (done || alreadySubmitted) {
    return (
      <><SiteHeader /><main className="grid min-h-[70vh] place-items-center bg-[#f6f7fb] p-4 sm:p-6">
        <div className="w-full max-w-md overflow-hidden rounded-[28px] border border-emerald-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-emerald-100 text-emerald-600"><Icon name="check" size={26} strokeWidth={2.2} /></span>
          <h1 className="mt-4 text-xl font-semibold text-slate-900">Thank you!</h1>
          <p className="mt-2 text-sm leading-6 text-slate-600">{done ? "Your feedback has been recorded." : "You have already submitted feedback for this exam."}</p>
          <Link href={`/stre/status#token=${encodeURIComponent(token)}`} className="btn-primary mt-5 inline-flex w-full sm:w-auto">Go to my status page</Link>
        </div>
      </main><MarketingFooter /></>
    );
  }

  return (
    <><SiteHeader /><main className="grid min-h-[70vh] place-items-center bg-[#f6f7fb] p-4 sm:p-6">
      <div className="w-full max-w-md overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
        <div className="light-hero relative isolate overflow-hidden bg-[#0e172a] px-5 py-7 text-white sm:px-8 sm:py-9">
          <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-indigo-500/30 blur-3xl" />
          <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-indigo-200">Exam feedback</p>
          <h1 className="relative mt-2 text-2xl font-semibold tracking-tight">How was your exam?</h1>
          <p className="relative mt-2 text-sm leading-6 text-slate-300">Your exam is complete. This takes less than a minute and helps us improve the exam experience.</p>
        </div>

        <div className="space-y-5 p-5 sm:p-8">
          <div className="space-y-5 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 sm:p-5">
            <StarPicker value={rating} onChange={setRating} label="Overall exam experience" />
            <StarPicker value={designRating} onChange={setDesignRating} label="Exam portal design & ease of use" />
            <div>
              <label htmlFor="comments" className="text-sm font-medium text-slate-800">Anything else you'd like to share? (optional)</label>
              <textarea
                id="comments"
                value={comments}
                onChange={(e) => setComments(e.target.value)}
                rows={3}
                maxLength={2000}
                className="mt-2 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm focus:border-indigo-400 focus:outline-none"
                placeholder="Your thoughts on the questions, timer, portal design, etc."
              />
            </div>
          </div>

          {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <button type="button" onClick={() => void submit()} disabled={submitting} className="btn-primary w-full !py-3">
            {submitting ? <Spinner /> : "Submit feedback"}
          </button>
        </div>
      </div>
    </main><MarketingFooter /></>
  );
}
