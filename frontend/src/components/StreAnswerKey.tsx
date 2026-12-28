"use client";
import { useState } from "react";
import { ApiError, api } from "@/lib/api";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Modal from "@/components/Modal";
import Spinner from "@/components/Spinner";

export type StreReview = {
  sections: { label: string; correct: number; wrong: number; unanswered: number; total: number; marks: string; out_of: string }[];
  questions: {
    number: number; section: string; text: string; options: { letter: string; text: string }[];
    your_answer: string; correct_answer: string; status: "correct" | "wrong" | "unanswered"; marks: string; objected: boolean;
  }[];
};

const STATUS = {
  correct: { label: "Correct", chip: "bg-emerald-100 text-emerald-800", ring: "border-emerald-200" },
  wrong: { label: "Wrong", chip: "bg-red-100 text-red-700", ring: "border-red-200" },
  unanswered: { label: "Not answered", chip: "bg-slate-100 text-slate-600", ring: "border-slate-200" },
} as const;

/** After results: section-wise marks and the answer key, with a one-time objection per question.
 *  `auth` is the same identity the result was opened with (email-link token, or roll no + DOB). */
export default function StreAnswerKey({ review, auth }: { review: StreReview; auth: { token: string } | { roll_no: string; date_of_birth: string } }) {
  const [filter, setFilter] = useState<"all" | "correct" | "wrong" | "unanswered">("all");
  const [objecting, setObjecting] = useState<StreReview["questions"][number] | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<number[]>([]);
  const rows = review.questions.filter((q) => filter === "all" || q.status === filter);
  const count = (s: keyof typeof STATUS) => review.questions.filter((q) => q.status === s).length;

  const send = async () => {
    if (!objecting) return;
    if (reason.trim().length < 10) { toast.error("Write at least 10 characters: why do you think the answer is wrong?"); return; }
    setBusy(true);
    try {
      const r = await api<{ detail: string }>("/stre/result/objection/", { method: "POST", silent: true, body: { ...auth, question_number: objecting.number, reason: reason.trim() } });
      toast.success(r.detail);
      setSent((x) => [...x, objecting.number]);
      setObjecting(null);
      setReason("");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message.replace(/^(detail|reason|question_number):\s*/, "") : "Could not send the objection.");
    } finally { setBusy(false); }
  };

  return (
    <section className="space-y-5 rounded-[28px] border border-slate-200 bg-white p-5 shadow-xl shadow-slate-200/70 sm:p-8">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Section-wise result</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[520px] text-sm">
            <thead><tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wider text-slate-500"><th className="py-2 pr-3">Section</th><th className="px-2 text-emerald-700">Correct</th><th className="px-2 text-red-600">Wrong</th><th className="px-2">Not answered</th><th className="pl-2 text-right">Marks</th></tr></thead>
            <tbody>
              {review.sections.map((s) => (
                <tr key={s.label} className="border-b border-slate-100">
                  <td className="py-2.5 pr-3 font-medium text-slate-900">{s.label}</td>
                  <td className="px-2 font-semibold text-emerald-700">{s.correct}</td>
                  <td className="px-2 font-semibold text-red-600">{s.wrong}</td>
                  <td className="px-2 text-slate-600">{s.unanswered}</td>
                  <td className="pl-2 text-right font-semibold text-slate-900">{s.marks} / {s.out_of}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold text-slate-900">Answer key</h2>
            <p className="mt-1 text-sm text-slate-500">Your answer and the correct answer for every question. If you think an answer is wrong, send an objection; the exam cell reviews it.</p>
          </div>
          <div className="flex flex-wrap gap-1.5 text-xs font-semibold">
            {([["all", `All ${review.questions.length}`], ["correct", `Correct ${count("correct")}`], ["wrong", `Wrong ${count("wrong")}`], ["unanswered", `Not answered ${count("unanswered")}`]] as const).map(([key, label]) => (
              <button key={key} type="button" onClick={() => setFilter(key)} className={`rounded-full border px-3 py-1.5 ${filter === key ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-200 bg-white text-slate-600 hover:border-indigo-300"}`}>{label}</button>
            ))}
          </div>
        </div>
        <ol className="mt-4 space-y-3">
          {rows.map((q) => {
            const st = STATUS[q.status];
            const objected = q.objected || sent.includes(q.number);
            return (
              <li key={q.number} className={`rounded-2xl border p-4 ${st.ring}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-semibold uppercase tracking-wider text-indigo-700">Q{q.number} · {q.section}</p>
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${st.chip}`}>{st.label} · {Number(q.marks) > 0 ? "+" : ""}{q.marks}</span>
                </div>
                <p className="mt-2 text-base font-medium text-slate-900">{q.text}</p>
                <ul className="mt-2 grid gap-1.5 sm:grid-cols-2">
                  {q.options.map((o) => {
                    const isCorrect = o.letter === q.correct_answer;
                    const isYours = o.letter === q.your_answer;
                    return (
                      <li key={o.letter} className={`flex items-start gap-2 rounded-xl border px-3 py-2 text-sm ${isCorrect ? "border-emerald-300 bg-emerald-50" : isYours ? "border-red-300 bg-red-50" : "border-slate-200"}`}>
                        <b className="w-4 shrink-0">{o.letter}</b><span className="flex-1">{o.text}</span>
                        {isCorrect && <span className="shrink-0 text-[11px] font-semibold text-emerald-700">Correct</span>}
                        {isYours && !isCorrect && <span className="shrink-0 text-[11px] font-semibold text-red-600">Your answer</span>}
                        {isYours && isCorrect && <span className="shrink-0 text-[11px] font-semibold text-emerald-700">· Yours</span>}
                      </li>
                    );
                  })}
                </ul>
                <div className="mt-2 flex justify-end">
                  {objected
                    ? <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-700"><Icon name="check" size={13} />Objection sent</span>
                    : <button type="button" onClick={() => { setObjecting(q); setReason(""); }} className="text-xs font-semibold text-indigo-700 hover:underline">Raise an objection</button>}
                </div>
              </li>
            );
          })}
        </ol>
      </div>

      {objecting && (
        <Modal title={`Objection: question ${objecting.number}`} onClose={() => setObjecting(null)}>
          <div className="space-y-3 text-sm text-slate-700">
            <p className="rounded-xl bg-slate-50 p-3 text-slate-800">{objecting.text}</p>
            <p>Answer key says <b>{objecting.correct_answer || "—"}</b>. Your answer: <b>{objecting.your_answer || "not answered"}</b>.</p>
            <label className="block text-xs font-semibold">Why do you think the answer is wrong?
              <textarea className="input mt-1.5" rows={4} maxLength={1500} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Explain the correct answer and, if you can, give a source (book, page)." />
            </label>
            <p className="text-xs text-slate-500">One objection per question, up to 10 in total. The exam cell replies by email. If it is accepted, marks are recalculated for everyone.</p>
            <div className="flex justify-end gap-2">
              <button type="button" className="btn-ghost" onClick={() => setObjecting(null)}>Cancel</button>
              <button type="button" className="btn-primary" disabled={busy} onClick={() => void send()}>{busy ? <Spinner /> : "Send objection"}</button>
            </div>
          </div>
        </Modal>
      )}
    </section>
  );
}
