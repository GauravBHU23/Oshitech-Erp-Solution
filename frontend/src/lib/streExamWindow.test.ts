import { describe, expect, it } from "vitest";
import { testWindowNow } from "./streExamWindow";

describe("testWindowNow", () => {
  it("gives today's IST date and a window starting 5 minutes ago", () => {
    const r = testWindowNow(new Date("2026-12-23T09:40:00Z"));
    expect(r).toEqual({ exam_date: "2026-12-23", online_window_start: "15:05", online_window_end: "18:10" });
  });
  it("never runs past midnight IST", () => {
    const r = testWindowNow(new Date("2026-12-23T17:00:00Z"));
    expect(r).toEqual({ exam_date: "2026-12-23", online_window_start: "22:25", online_window_end: "23:59" });
  });
});
