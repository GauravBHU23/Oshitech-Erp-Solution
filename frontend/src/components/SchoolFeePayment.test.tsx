import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { loadCashfree } from "@/lib/stre";
import { SchoolFeePaymentButton, SchoolFeePaymentReturn } from "./SchoolFeePayment";

vi.mock("@/lib/api", () => ({ api: vi.fn() }));
vi.mock("@/lib/stre", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/lib/stre")>(),
  loadCashfree: vi.fn(),
}));

describe("School fee checkout", () => {
  let container: HTMLDivElement;
  let root: ReturnType<typeof createRoot>;

  beforeEach(() => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    vi.mocked(api).mockReset();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
    vi.unstubAllGlobals();
  });

  it("opens hosted checkout using the server session and sends no client amount", async () => {
    const checkout = vi.fn().mockResolvedValue({ redirect: true });
    vi.stubGlobal("Cashfree", () => ({ checkout }));
    vi.mocked(loadCashfree).mockResolvedValue(true);
    vi.mocked(api).mockResolvedValue({ status: "ready", checkout_id: "checkout-1", payment_session_id: "session-1", mode: "sandbox" });
    const refresh = vi.fn();

    await act(async () => root.render(<SchoolFeePaymentButton invoiceId="invoice-1" amount="975.00" refresh={refresh} />));
    await act(async () => container.querySelector("button")?.click());

    expect(api).toHaveBeenCalledWith("/fee-invoices/invoice-1/checkout/", { method: "POST", silent: true });
    expect(checkout).toHaveBeenCalledWith({ paymentSessionId: "session-1", redirectTarget: "_self" });
    expect(refresh).not.toHaveBeenCalled();
  });

  it("waits for backend confirmation before offering a receipt", async () => {
    vi.mocked(api).mockResolvedValueOnce({ status: "pending", checkout_id: "checkout-1" })
      .mockResolvedValueOnce({ status: "paid", checkout_id: "checkout-1", payment_id: "payment-1" });
    const refresh = vi.fn();

    await act(async () => root.render(<SchoolFeePaymentReturn checkoutId="checkout-1" refresh={refresh} />));
    expect(container.textContent).toContain("Payment confirmation is pending");
    expect(container.querySelector("a")).toBeNull();

    await act(async () => container.querySelector("button")?.click());
    expect(container.querySelector("a")?.getAttribute("href")).toBe("/fees/receipt/payment-1");
    expect(refresh).toHaveBeenCalledOnce();
  });
});
