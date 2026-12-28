import { describe, expect, it } from "vitest";
import { isTrackedPath } from "./GoogleAnalytics";

describe("isTrackedPath", () => {
  it("tracks public marketing pages", () => {
    for (const p of ["/", "/about", "/plans/", "/stre", "/stre/about", "/modules/fees"]) expect(isTrackedPath(p)).toBe(true);
  });
  it("never tracks login, portal, candidate or exam pages", () => {
    for (const p of ["/login", "/dashboard", "/stre-admin/registrations", "/stre/exam", "/stre/status", "/stre/candidate/login", "/stre/result", "/stre/certificate/x", "/manage/support", "/verify/abc"]) expect(isTrackedPath(p)).toBe(false);
  });
});
