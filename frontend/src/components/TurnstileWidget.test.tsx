import { act } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";

it("recovers from a failed verification script without reloading the page", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubEnv("NEXT_PUBLIC_TURNSTILE_SITE_KEY", "test-site");
  const { default: Widget } = await import("./TurnstileWidget");
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  const change = vi.fn();
  const script = () => document.querySelector<HTMLScriptElement>('script[src*="challenges.cloudflare.com/turnstile"]')!;
  try {
    await act(async () => root.render(<Widget token="" onChange={change} />));
    await act(async () => { script().dispatchEvent(new Event("error")); });
    expect(host.textContent).toContain("Retry verification");
    expect(script()).toBeNull();
    await act(async () => { host.querySelector("button")!.click(); });
    window.turnstile = {
      render: vi.fn((_node, options) => {
        (options.callback as (token: string) => void)("verified");
        return "test-widget";
      }),
      remove: vi.fn(),
      reset: vi.fn(),
    };
    await act(async () => { script().dispatchEvent(new Event("load")); });
    expect(change).toHaveBeenLastCalledWith("verified");
    expect(host.textContent).not.toContain("Retry verification");
  } finally {
    await act(async () => root.unmount());
    host.remove();
    script()?.remove();
    delete window.turnstile;
    delete window.__turnstileLoad;
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  }
});
