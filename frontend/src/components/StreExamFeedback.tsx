"use client";

import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";

/** Shown right after the exam ends: how the exam went + how easy the portal was. Uses the
 *  same one-time feedback endpoint as the emailed feedback link. */

const MOODS = [
  { value: 1, face: "😟", label: "Very difficult" },
  { value: 2, face: "🙁", label: "Difficult" },
  { value: 3, face: "😐", label: "Okay" },
  { value: 4, face: "🙂", label: "Good" },
  { value: 5, face: "😄", label: "Very good" },
] as const;

const QUICK = ["Questions were clear", "Time was enough", "Time was short", "Website was easy to use", "Faced a technical problem", "Camera check was easy"] as const;

export function buildFeedbackComments(chips: string[], text: string) {
  return [chips.length ? `Quick notes: ${chips.join("; ")}` : "", text.trim()].filter(Boolean).join("\n\n").slice(0, 2000);
}

export default function StreExamFeedback({ token, onDone }: { token: string; onDone?: () => void }) {
  const [state, setState] = useState<"loading" | "form" | "done" | "already" | "unavailable">("loading");
  const [rating, setRating] = useState(0);
  const [design, setDesign] = useState(0);
  const [chips, setChips] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    api<{ already_submitted: boolean }>(`/stre/exam/feedback/?token=${encodeURIComponent(token)}`, { silent: true })
      .then((d) => { if (alive) setState(d.already_submitted ? "already" : "form"); })
      .catch(() => { if (alive) setState("unavailable"); });
    return () => { alive = false; };
  }, [token]);

  useEffect(() => { if (state === "done" || state === "already") onDone?.(); }, [state, onDone]);

  const send = async () => {
    if (!rating || !design) { setError("Please choose how the exam was and rate the website."); return; }
    setBusy(true);
    setError("");
    try {
      await api("/stre/exam/feedback/", { method: "POST", body: { token, rating, design_rating: design, comments: buildFeedbackComments(chips, text) }, silent: true });
      setState("done");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not send your feedback. Please try again.");
    } finally { setBusy(false); }
  };

  if (state === "loading") return <p className="py-6 text-center text-sm text-slate-500"><Spinner className="mr-2" />Loading feedback…</p>;
  if (state === "unavailable") return null;
  if (state === "done" || state === "already") return <div role="status" className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-center">
    <p className="font-semibold text-emerald-900">Thank you for your feedback!</p>
    <p className="mt-1 text-sm text-emerald-800">{state === "done" ? "It helps us make the next exam better." : "You have already shared feedback for this exam."}</p>
  </div>;

  return <div className="space-y-5 text-left">
    <div>
      <p className="text-sm font-semibold text-slate-900">How was your exam?</p>
      <div className="mt-2 grid grid-cols-5 gap-2" role="radiogroup" aria-label="How was your exam">
        {MOODS.map((m) => <button key={m.value} type="button" role="radio" aria-checked={rating === m.value} onClick={() => { setRating(m.value); setError(""); }}
          className={`flex flex-col items-center gap-1 rounded-2xl border px-1 py-3 transition ${rating === m.value ? "border-indigo-500 bg-indigo-50 shadow-sm" : "border-slate-200 bg-white hover:border-indigo-200"}`}>
          <span className={`text-2xl transition ${rating && rating !== m.value ? "opacity-40 grayscale" : ""}`} aria-hidden="true">{m.face}</span>
          <span className="text-[10px] font-semibold leading-tight text-slate-600 sm:text-[11px]">{m.label}</span>
        </button>)}
      </div>
    </div>

    <div>
      <p className="text-sm font-semibold text-slate-900">How easy was the exam website to use?</p>
      <div className="mt-2 flex gap-1" role="radiogroup" aria-label="Website ease of use">
        {[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" role="radio" aria-checked={design === n} aria-label={`${n} star${n === 1 ? "" : "s"}`} onClick={() => { setDesign(n); setError(""); }}
          className={`rounded-lg p-1 transition ${n <= design ? "text-amber-500" : "text-slate-300 hover:text-amber-300"}`}>
          <Icon name="star" size={30} strokeWidth={1.5} className={n <= design ? "fill-current" : ""} />
        </button>)}
      </div>
    </div>

    <div>
      <p className="text-sm font-semibold text-slate-900">Anything you noticed? <span className="font-normal text-slate-400">(tap any)</span></p>
      <div className="mt-2 flex flex-wrap gap-2">
        {QUICK.map((c) => { const on = chips.includes(c); return <button key={c} type="button" aria-pressed={on} onClick={() => setChips((x) => on ? x.filter((y) => y !== c) : [...x, c])}
          className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300"}`}>{c}</button>; })}
      </div>
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={1500} className="input mt-3" placeholder="Tell us more (optional): questions, timer, website, anything." />
    </div>

    {error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
    <button type="button" onClick={() => void send()} disabled={busy} className="btn-primary w-full !py-3">{busy ? <Spinner /> : "Send feedback"}</button>
  </div>;
}
