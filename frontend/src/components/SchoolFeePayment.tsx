"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { rupees } from "@/lib/resources";
import { loadCashfree, openPhonePe } from "@/lib/stre";

type Checkout =
  | { status: "ready"; checkout_id: string; provider: "phonepe"; redirect_url: string }
  | { status: "ready"; checkout_id: string; provider?: undefined; payment_session_id: string; mode: "production" | "sandbox" }
  | { status: "pending" | "expired"; checkout_id: string }
  | { status: "paid"; checkout_id: string; payment_id: string };

const verify = (id: string) => api<Checkout>(`/fee-checkouts/${encodeURIComponent(id)}/verify/`, { method: "POST", silent: true });

function statusMessage(result: Checkout) {
  if (result.status === "paid") return "Payment confirmed.";
  if (result.status === "expired") return "This checkout expired. Open the invoice to start again.";
  return "Payment confirmation is pending. Check the status again in a moment.";
}

export function SchoolFeePaymentButton({ invoiceId, amount, refresh }: { invoiceId: string; amount: string; refresh: () => void }) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Checkout>();
  const [error, setError] = useState("");

  async function pay() {
    setBusy(true);
    setError("");
    try {
      let current: Checkout;
      if (result?.status === "pending") {
        current = await verify(result.checkout_id);
      } else {
        current = await api<Checkout>(`/fee-invoices/${invoiceId}/checkout/`, { method: "POST", silent: true });
        if (current.status === "ready" && current.provider === "phonepe") {
          const outcome = await openPhonePe(current.redirect_url);
          if (outcome === "redirected") return;
          current = await verify(current.checkout_id);
          if (outcome === "cancelled" && current.status !== "paid") {
            setError("Checkout did not complete. You can reopen it or check the status from this invoice.");
            setResult(undefined);
            return;
          }
        } else if (current.status === "ready") {
          if (!(await loadCashfree()) || !window.Cashfree) throw new Error("Could not load the payment window. Try again.");
          const response = await window.Cashfree({ mode: current.mode }).checkout({ paymentSessionId: current.payment_session_id, redirectTarget: "_self" });
          if (response?.redirect) return;
          current = await verify(current.checkout_id);
          if (response?.error && current.status !== "paid") {
            setError("Checkout did not complete. You can reopen it or check the status from this invoice.");
            setResult(undefined);
            return;
          }
        }
      }
      setResult(current);
      if (current.status === "paid") refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check the online payment.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="mt-3 space-y-2">
    {result?.status !== "paid" && <button type="button" className="btn-primary" disabled={busy} onClick={() => void pay()}>
      {busy ? "Please wait…" : result?.status === "pending" ? "Check payment status" : `Pay ${rupees(amount)} online`}
    </button>}
    {error ? <p role="alert" className="text-xs text-red-700">{error}</p> : result && <p role="status" className="text-xs text-slate-600">{statusMessage(result)}</p>}
    {result?.status === "pending" && <button type="button" className="btn-ghost" disabled={busy} onClick={() => setResult(undefined)}>Back to checkout</button>}
  </div>;
}

export function SchoolFeePaymentReturn({ checkoutId, refresh }: { checkoutId: string; refresh: () => void }) {
  const [result, setResult] = useState<Checkout>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const check = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const current = await verify(checkoutId);
      setResult(current);
      if (current.status === "paid") refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check the online payment.");
    } finally {
      setBusy(false);
    }
  }, [checkoutId, refresh]);

  useEffect(() => { void check(); }, [check]);

  return <section className="rounded-xl border border-slate-200 bg-white p-4" aria-live="polite">
    <p className="text-sm text-slate-700">{busy ? "Checking payment status…" : error || (result && statusMessage(result))}</p>
    {result?.status === "paid" ? <Link href={`/fees/receipt/${result.payment_id}`} className="btn-ghost mt-2">View receipt</Link>
      : result?.status !== "expired" && !busy && <button type="button" className="btn-ghost mt-2" onClick={() => void check()}>Check again</button>}
  </section>;
}
