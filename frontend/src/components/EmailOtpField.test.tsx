import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "@/lib/api";
import EmailOtpField from "./EmailOtpField";

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: vi.fn() };
});
vi.mock("@/lib/toast", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const apiMock = vi.mocked(api);

function Harness() {
  const [email, setEmail] = useState("asha@example.com");
  const [token, setToken] = useState("");
  return <EmailOtpField value={email} onChange={setEmail} token={token} onToken={setToken} endpointPrefix="/auth/registration-otp" />;
}

describe("EmailOtpField", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    apiMock.mockReset();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("counts the server's 'please wait' time down live instead of freezing it", async () => {
    apiMock.mockRejectedValueOnce(new ApiError(400, "email: Please wait 3 seconds before requesting another OTP."));
    await act(async () => root.render(<Harness />));

    const button = () => container.querySelector<HTMLButtonElement>("button")!;
    await act(async () => { button().click(); await Promise.resolve(); });

    expect(container.textContent).toContain("Please wait 3 seconds");
    expect(button().textContent).toBe("Wait 3s");
    expect(button().disabled).toBe(true);

    await act(async () => { vi.advanceTimersByTime(1000); });
    expect(container.textContent).toContain("Please wait 2 seconds");
    expect(button().textContent).toBe("Wait 2s");

    await act(async () => { vi.advanceTimersByTime(1000); });
    await act(async () => { vi.advanceTimersByTime(1000); });
    expect(container.textContent).not.toContain("Please wait");
    expect(button().textContent).toBe("Verify email");
    expect(button().disabled).toBe(false);
  });
});
