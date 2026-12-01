"use client";

import { useEffect, useState } from "react";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";
import StreShell from "@/components/StreShell";
import { NGROK_SKIP_BROWSER_WARNING_HEADERS } from "@/lib/api";

export default function StreAdmitCardDownloadPage() {
  const [message, setMessage] = useState("Preparing your admit card…");
  const [busy, setBusy] = useState(true);

  useEffect(() => {
    const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
    window.history.replaceState(null, "", "/stre/admit-card");
    if (!token) {
      setMessage("This admit-card link is incomplete. Open the status link from your registration email and try again.");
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

  return (
    <StreShell support={false} notices={false}>
      <section className="mx-auto max-w-lg rounded-[28px] border border-slate-200 bg-white p-8 text-center shadow-xl">
        <span className={`mx-auto grid h-14 w-14 place-items-center rounded-2xl ${busy ? "bg-indigo-50 text-indigo-600" : "bg-emerald-50 text-emerald-700"}`}>
          {busy ? <Spinner /> : <Icon name="ticket" size={26} />}
        </span>
        <h1 className="mt-4 text-xl font-semibold text-slate-900">Secure admit-card download</h1>
        <p role="status" aria-live="polite" className="mt-2 text-sm leading-6 text-slate-600">{message}</p>
        {!busy && <a href="/stre/status" className="btn-primary mt-5">Open registration status</a>}
      </section>
    </StreShell>
  );
}
