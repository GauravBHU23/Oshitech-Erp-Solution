import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { getStrePublicInfo } from "./strePublic";

describe("API requests", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("adds the Ngrok browser-warning bypass header", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      text: async () => '{"status":"ok"}',
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(api("/health/")).resolves.toEqual({ status: "ok" });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/health/",
      expect.objectContaining({
        headers: expect.objectContaining({
          "ngrok-skip-browser-warning": "true",
        }),
      })
    );
  });

  it("preserves caller-supplied headers", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      text: async () => "[]",
    });
    vi.stubGlobal("fetch", fetchMock);

    await api("/live-chat/conversation/messages/", {
      headers: { "X-Chat-Token": "visitor-token" },
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/live-chat/conversation/messages/",
      expect.objectContaining({
        headers: expect.objectContaining({
          "X-Chat-Token": "visitor-token",
          "ngrok-skip-browser-warning": "true",
        }),
      })
    );
  });

  it("bounds registration uploads and never automatically repeats a timed-out submission", async () => {
    document.cookie = "csrftoken=test; path=/";
    const fetchMock = vi.fn().mockRejectedValue(Object.assign(new Error(), { name: "TimeoutError" }));
    vi.stubGlobal("fetch", fetchMock);
    try {
      await expect(api("/stre/register/", { method: "POST", body: new FormData(), silent: true }))
        .rejects.toThrow("could not confirm submission");
      expect(fetchMock).toHaveBeenCalledTimes(1);
      expect(fetchMock.mock.calls[0][1].signal).toBeDefined();
    } finally {
      document.cookie = "csrftoken=; Max-Age=0; path=/";
    }
  });

  it("reports a long Retry-After without sending an early retry", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response('{"detail":"Request was throttled."}', { status: 429, headers: { "Retry-After": "42" } }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(api("/stre/public/")).rejects.toMatchObject({
      status: 429, retryAfterSeconds: 42, message: "We're seeing unusually high traffic right now. Please wait a moment and try again.",
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("shares the STRE details request and lets users retry after an error", async () => {
    const details = { exam: null, results_published: false };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(null, { status: 429 }))
      .mockResolvedValueOnce(new Response(null, { status: 429 }))
      .mockResolvedValueOnce(Response.json(details));
    vi.stubGlobal("fetch", fetchMock);

    const first = getStrePublicInfo();
    expect(getStrePublicInfo()).toBe(first);
    await expect(first).rejects.toMatchObject({ status: 429 });
    await expect(getStrePublicInfo()).resolves.toEqual(details);
    await expect(getStrePublicInfo()).resolves.toEqual(details);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("does not expire the session when token refresh is throttled", async () => {
    const expired = vi.fn();
    window.addEventListener("auth:expired", expired);
    document.cookie = "csrftoken=test-token; path=/";
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(null, { status: 429, headers: { "Retry-After": "1" } }));
    vi.stubGlobal("fetch", fetchMock);

    try {
      await expect(api("/fee-invoices/")).rejects.toMatchObject({ status: 429, retryAfterSeconds: 1 });
      expect(expired).not.toHaveBeenCalled();
      expect(fetchMock).toHaveBeenCalledTimes(2);
    } finally {
      window.removeEventListener("auth:expired", expired);
      document.cookie = "csrftoken=; Max-Age=0; path=/";
    }
  });
});
