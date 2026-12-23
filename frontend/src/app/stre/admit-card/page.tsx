"use client";
import HeroArtwork from "@/components/HeroArtwork";

import { useEffect, useState } from "react";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreShell from "@/components/StreShell";
import { NGROK_SKIP_BROWSER_WARNING_HEADERS } from "@/lib/api";

export default function StreAdmitCardDownloadPage() {
  const [message, setMessage] = useState("Preparing your admit card…");
  const [busy, setBusy] = useState(true);
  const [noToken, setNoToken] = useState(false);

  useEffect(() => {
    const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
    window.history.replaceState(null, "", "/stre/admit-card");
    if (!token) {
      setNoToken(true);
      setBusy(false);
      return;
    }

    fetch("/api/v1/stre/admit-card/download/", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { ...NGROK_SKIP_BROWSER_WARNING_HEADERS, "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    }).then(async (response) => {
      if (!response.ok) {
        const body: unknown = await response.json().catch(() => null);
        const detail = body && typeof body === "object" && "detail" in body && typeof body.detail === "string" ? body.detail : "Could not download the admit card.";
        throw new Error(detail);
      }
      const file = await response.blob();
      if (!file.size) throw new Error("The admit-card file was empty. Please try again from your status page.");
      const objectUrl = URL.createObjectURL(file);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = "STRE-Admit-Card.pdf";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
      setMessage("Your admit card has been downloaded.");
    }).catch((error: unknown) => {
      setMessage(error instanceof Error ? error.message : "Could not download the admit card.");
    }).finally(() => setBusy(false));
  }, []);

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
              <p className="mt-3 text-xs leading-5 text-slate-500">Enter your registration number and mobile number on the status page to download it, once it is issued.</p>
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
        <div className={`px-5 py-10 text-center transition-colors sm:px-10 sm:py-14 ${busy ? "bg-indigo-50/60" : "bg-emerald-50/50"}`}>
          <span className={`mx-auto grid h-16 w-16 place-items-center rounded-2xl ${busy ? "bg-indigo-100 text-indigo-600" : "bg-emerald-100 text-emerald-700"}`}>
            {busy ? <Spinner /> : <Icon name="ticket" size={30} />}
          </span>
          <h1 className="mt-5 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">Admit-card download</h1>
          <p role="status" aria-live="polite" className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">{message}</p>
          {!busy && <a href="/stre/status" className="btn-primary mt-6 w-full sm:w-auto">Open registration status</a>}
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
