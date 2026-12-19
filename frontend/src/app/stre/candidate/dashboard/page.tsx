"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { formatDate } from "@/lib/stre";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreShell from "@/components/StreShell";

interface CandidateMe {
  registration_no: string; full_name: string; roll_no: string;
  status: string; status_label: string; exam_mode: string;
  exam_title: string; exam_date: string; access_token: string;
}

export default function StreCandidateDashboardPage() {
  const router = useRouter();
  const [me, setMe] = useState<CandidateMe | null>(null);
  const [error, setError] = useState("");
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    api<CandidateMe>("/stre/candidate/me/", { silent: true })
      .then(setMe)
      .catch((err) => {
        if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
          router.replace("/stre/candidate/login");
          return;
        }
        setError(err instanceof ApiError ? err.message : "Could not load your dashboard.");
      });
  }, [router]);

  const logout = async () => {
    setLoggingOut(true);
    try {
      await api("/stre/candidate/logout/", { method: "POST" });
    } finally {
      router.replace("/stre/candidate/login");
    }
  };

  if (error) {
    return (
      <StreShell notices={false}>
        <div className="mx-auto max-w-md overflow-hidden rounded-[28px] border border-red-200 bg-white p-6 text-center shadow-xl shadow-slate-200/70 sm:p-8">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-red-100 text-red-600"><Icon name="close" size={22} strokeWidth={2.2} /></span>
          <p className="mt-4 text-sm text-red-700">{error}</p>
          <Link href="/stre/candidate/login" className="btn-primary mt-4 inline-flex w-full sm:w-auto">Back to login</Link>
        </div>
      </StreShell>
    );
  }

  if (!me) {
    return <StreShell notices={false}><p className="text-sm text-slate-500"><Spinner className="mr-2" />Loading your dashboard…</p></StreShell>;
  }

  return (
    <StreShell notices={false} wide>
      <section className="relative isolate mb-5 overflow-hidden rounded-[28px] bg-[#0e172a] px-5 py-9 text-white sm:px-8 sm:py-11">
        <div aria-hidden="true" className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-indigo-500/30 blur-3xl" />
        <div aria-hidden="true" className="pointer-events-none absolute -bottom-24 left-1/3 h-60 w-60 rounded-full bg-fuchsia-400/15 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[.2em] text-indigo-200">STRE Candidate Portal</p>
            <h1 className="mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Welcome, {me.full_name}</h1>
            <p className="mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Here's everything about your STRE registration in one place.</p>
          </div>
          <button type="button" onClick={() => void logout()} disabled={loggingOut} className="shrink-0 rounded-lg border border-white/30 bg-white/10 px-3 py-2 text-xs font-semibold text-white hover:bg-white/20">
            {loggingOut ? <Spinner /> : "Sign out"}
          </button>
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,0.82fr)_minmax(0,1.18fr)] lg:items-start">
        <aside aria-labelledby="stre-dashboard-summary-title" className="rounded-[28px] border border-indigo-100 bg-white p-6 shadow-lg shadow-indigo-950/[0.04] sm:p-8">
          <h2 id="stre-dashboard-summary-title" className="text-xs font-semibold uppercase tracking-[.16em] text-indigo-600">Your details</h2>
          <div className="mt-4 space-y-3">
            <div className="rounded-xl border border-slate-200 p-3"><p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Registration number</p><p className="mt-1 select-all font-mono text-lg font-bold text-slate-900">{me.registration_no}</p></div>
            <div className="rounded-xl border border-slate-200 p-3"><p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Status</p><p className="mt-1 text-sm font-semibold text-slate-900">{me.status_label}</p></div>
            {me.roll_no && <div className="rounded-xl border border-slate-200 p-3"><p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Roll number</p><p className="mt-1 text-sm font-semibold text-slate-900">{me.roll_no}</p></div>}
            <div className="rounded-xl border border-slate-200 p-3"><p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Exam</p><p className="mt-1 text-sm font-semibold text-slate-900">{me.exam_title} — {formatDate(me.exam_date)}</p></div>
          </div>
        </aside>

        <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
          <div className="space-y-5 p-5 sm:p-8">
            <h2 className="text-lg font-semibold text-slate-900">Quick actions</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {me.status === "admit_card_issued" && (
                <Link href={`/stre/admit-card#token=${encodeURIComponent(me.access_token)}`} className="btn-primary flex items-center justify-center gap-2 !py-3"><Icon name="idcard" size={16} />Download admit card</Link>
              )}
              {me.exam_mode === "online" && me.status === "admit_card_issued" && (
                <a href={`/stre/exam#token=${encodeURIComponent(me.access_token)}`} className="btn-primary flex items-center justify-center gap-2 !py-3"><Icon name="exam" size={16} />Start / resume exam</a>
              )}
              <Link href={`/stre/status#token=${encodeURIComponent(me.access_token)}`} className="btn-ghost flex items-center justify-center gap-2 !py-3"><Icon name="eye" size={16} />Full status page</Link>
              <Link href={`/stre/result#token=${encodeURIComponent(me.access_token)}`} className="btn-ghost flex items-center justify-center gap-2 !py-3"><Icon name="award" size={16} />My result</Link>
            </div>
          </div>
        </section>
      </div>
    </StreShell>
  );
}
