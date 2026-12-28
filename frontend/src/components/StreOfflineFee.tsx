"use client";
import { useState } from "react";
import { downloadStrePdf } from "@/lib/streDownload";
import { toast } from "@/lib/toast";
import Icon from "@/components/Icon";
import Spinner from "@/components/Spinner";

/** Offline candidates pay in cash at the exam cell; until then they only get the registration slip. */
export default function StreOfflineFee({ token, amount }: { token: string; amount: string | number }) {
  const [busy, setBusy] = useState(false);
  const fee = Number(amount);
  const download = async () => {
    if (busy) return;
    setBusy(true);
    try {
      await downloadStrePdf("/api/v1/stre/registration/download/", token, "STRE-Registration-Slip.pdf", "Could not download the registration slip. Please try again.");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not download the registration slip. Please try again.");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950 sm:p-5">
      <p className="flex items-center gap-2 font-semibold"><Icon name="wallet" size={18} />Pay the fee{fee > 0 ? ` of ₹${fee.toLocaleString("en-IN")}` : ""} in cash at the STRE exam cell</p>
      <ul className="mt-2 space-y-1 leading-6 text-amber-900">
        <li>• Take your registration slip with you when you pay.</li>
        <li>• Your roll number and admit card are given after the exam cell records your payment.</li>
      </ul>
      <button type="button" onClick={() => void download()} disabled={busy} className="btn-primary mt-4 w-full !py-3 sm:w-auto">
        {busy ? <><Spinner className="mr-2" />Downloading…</> : <><Icon name="ticket" size={16} className="mr-2" />Download registration slip</>}
      </button>
    </div>
  );
}
