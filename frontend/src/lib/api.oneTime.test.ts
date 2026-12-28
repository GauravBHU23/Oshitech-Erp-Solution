import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, api } from "./api";

afterEach(() => { vi.unstubAllGlobals(); });

describe("api() with a one-time captcha", () => {
  it("does not refresh and resend a wrong-login 401, so the real message shows", async () => {
    document.cookie = "csrftoken=test";
    const fetchMock = vi.fn(async (url: RequestInfo | URL) => (String(url).includes("/auth/csrf/") || String(url).includes("/auth/refresh/"))
      ? new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } })
      : new Response(JSON.stringify({ detail: "Invalid registration number or password." }), { status: 401, headers: { "Content-Type": "application/json" } }));
    vi.stubGlobal("fetch", fetchMock);
    const err = await api("/stre/candidate/login/", { method: "POST", silent: true, body: { registration_no: "X", password: "01012010", captcha_id: "c", captcha: "ABCDE", turnstile_token: "t" } }).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(401);
    expect((err as ApiError).message).toMatch(/Invalid registration number or password/);
    expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("/stre/candidate/login/"))).toHaveLength(1);
  });
});
