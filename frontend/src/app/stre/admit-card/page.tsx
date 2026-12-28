"use client";
import HeroArtwork from "@/components/HeroArtwork";

import { useEffect, useState } from "react";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreShell from "@/components/StreShell";
import { NGROK_SKIP_BROWSER_WARNING_HEADERS } from "@/lib/api";

type Profile = { full_name: string; roll_no: string; registration_no: string; exam_title: string; photo_url: string | null };

export default function StreAdmitCardDownloadPage() {
  const [token, setToken] = useState("");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [noToken, setNoToken] = useState(false);

  useEffect(() => {
    const t = new URLSearchParams(window.location.hash.slice(1)).get("token");
    window.history.replaceState(null, "", "/stre/admit-card");
    if (!t) { setNoToken(true); return; }
    setToken(t);
    // Show who this admit card belongs to; the PDF downloads only when the candidate asks for it.
    fetch("/api/v1/stre/exam/candidate/", {
      method: "POST", cache: "no-store", credentials: "same-origin",
      headers: { ...NGROK_SKIP_BROWSER_WARNING_HEADERS, "Content-Type": "application/json" },
      body: JSON.stringify({ token: t }),
    }).then((r) => (r.ok ? r.json() : null)).then((d: Profile | null) => { if (d) setProfile(d); }).catch(() => {});
  }, []);

  const download = async () => {
    if (!token || busy) return;
    setBusy(true); setError(""); setMessage("Preparing your admit card…");
    try {
      const response = await fetch("/api/v1/stre/admit-card/download/", {
        method: "POST", cache: "no-store", credentials: "same-origin",
        headers: { ...NGROK_SKIP_BROWSER_WARNING_HEADERS, "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
      if (!response.ok) {
        const body: unknown = await response.json().catch(() => null);
        throw new Error(body && typeof body === "object" && "detail" in body && typeof body.detail === "string" ? body.detail : "Could not download the admit card.");
      }
      const file = await response.blob();
      if (!file.size) throw new Error("The admit-card file was empty. Please try again.");
      const objectUrl = URL.createObjectURL(file);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = `STRE-Admit-Card${profile?.roll_no ? `-${profile.roll_no}` : ""}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
      setDone(true);
      setMessage("Your admit card has been downloaded. Print it and bring it to the exam centre with a photo ID.");
    } catch (e) {
      setMessage("");
      setError(e instanceof Error ? e.message : "Could not download the admit card.");
    } finally { setBusy(false); }
  };

  if (noToken) {
    return (
      <StreShell support={false} notices={false} wide>
        <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
          <div className="illustrated-hero relative isolate overflow-hidden bg-gradient-to-br from-[#0e172a] via-[#16213f] to-[#1a1033] px-5 py-9 text-white sm:px-8 sm:py-11">
            <HeroArtwork file="14-stre-icon-admit-card" />
            <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-amber-400/20 blur-3xl" />
            <p className="relative text-[11px] font-bold uppercase tracking-[.2em] text-amber-200">Student Talent Recognition Exam</p>
            <h1 className="relative mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Your STRE admit card</h1>
            <p className="relative mt-3 max-w-xl text-sm leading-6 text-slate-300 sm:text-base">Your admit card is a secure PDF — open it from the link in your status email, or fetch it below using your registration number.</p>
          </div>
          <div className="p-5 sm:p-8">
            <div aria-hidden="true" className="mx-auto max-w-md overflow-hidden rounded-2xl border-2 border-dashed border-amber-300 bg-amber-50/60">
              <div className="flex items-center justify-between border-b border-dashed border-amber-300 bg-amber-100/70 px-5 py-3">
                <span className="text-xs font-bold uppercase tracking-[.14em] text-amber-900">STRE Admit Card</span>
                <Icon name="award" size={18} className="text-amber-700" />
              </div>
              <div className="flex gap-4 p-5">
                <div className="grid h-20 w-16 shrink-0 place-items-center rounded-lg border border-amber-200 bg-white text-amber-300"><Icon name="student" size={28} /></div>
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="h-2.5 w-3/4 rounded-full bg-amber-200/80" />
                  <div className="h-2.5 w-1/2 rounded-full bg-amber-200/60" />
                  <div className="h-2.5 w-2/3 rounded-full bg-amber-200/60" />
                  <div className="h-2.5 w-1/3 rounded-full bg-amber-200/60" />
                </div>
              </div>
            </div>
            <div className="mx-auto mt-6 max-w-md text-center">
              <a href="/stre/status" className="btn-primary w-full sm:w-auto">
                <Icon name="ticket" size={16} className="mr-2" />Get my admit card
              </a>
              <p className="mt-3 text-xs leading-5 text-slate-500">Enter your registration number and date of birth on the status page to download it, once it is issued.</p>
            </div>
          </div>
          <div className="grid gap-4 border-t border-slate-100 p-5 text-xs text-slate-600 sm:grid-cols-3 sm:p-8">
            <p className="flex items-start gap-2"><Icon name="idcard" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Carries your registration number and photo</p>
            <p className="flex items-start gap-2"><Icon name="calendar" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Shows your exam date, time and venue</p>
            <p className="flex items-start gap-2"><Icon name="shield" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Lists what to bring on exam day</p>
          </div>
        </section>
      </StreShell>
    );
  }

  return (
    <StreShell support={false} notices={false} wide>
      <section className="overflow-hidden rounded-[28px] border border-slate-200 bg-white shadow-xl shadow-slate-200/70">
        <div className="px-5 py-9 text-center sm:px-10 sm:py-12">
          <span className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-indigo-100 text-indigo-600"><Icon name="ticket" size={30} /></span>
          <h1 className="mt-5 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Your admit card</h1>
          {profile ? <div className="mx-auto mt-5 flex max-w-md items-center gap-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 text-left">
            {profile.photo_url && <img src={profile.photo_url} alt="" className="h-16 w-14 shrink-0 rounded-lg border border-slate-200 object-cover" />}
            <dl className="grid min-w-0 flex-1 gap-1 text-sm">
              <div><dt className="sr-only">Name</dt><dd className="truncate font-semibold text-slate-900">{profile.full_name}</dd></div>
              <div className="text-xs text-slate-600">Roll no. <b className="text-slate-800">{profile.roll_no || "not assigned yet"}</b> · {profile.registration_no}</div>
              <div className="truncate text-xs text-slate-500">{profile.exam_title}</div>
            </dl>
          </div> : <p className="mt-3 text-sm text-slate-500">Download, print and bring it to the exam centre with a valid photo ID.</p>}
          {error && <p role="alert" className="mx-auto mt-4 max-w-md rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          {message && <p role="status" aria-live="polite" className={`mx-auto mt-4 max-w-md text-sm leading-6 ${done ? "text-emerald-700" : "text-slate-600"}`}>{message}</p>}
          <div className="mt-6 flex flex-col items-center justify-center gap-2 sm:flex-row">
            <button type="button" onClick={() => void download()} disabled={busy || !token} className="btn-primary w-full !py-3 sm:w-auto sm:px-8">{busy ? <Spinner /> : <><Icon name="download" size={16} className="mr-2" />{done ? "Download again" : "Download admit card (PDF)"}</>}</button>
            <a href="/stre/status" className="btn-ghost w-full !py-3 sm:w-auto">Registration status</a>
          </div>
        </div>
        <div className="grid gap-4 border-t border-slate-100 p-5 text-xs text-slate-600 sm:grid-cols-3 sm:p-8">
          <p className="flex items-start gap-2"><Icon name="idcard" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Carries your registration number and photo</p>
          <p className="flex items-start gap-2"><Icon name="calendar" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Shows your exam date, time and venue</p>
          <p className="flex items-start gap-2"><Icon name="shield" size={16} className="mt-0.5 shrink-0 text-indigo-600" />Lists what to bring on exam day</p>
        </div>
      </section>
    </StreShell>
  );
}
