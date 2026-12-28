import { describe, expect, it } from "vitest";
import { examStartsAt } from "./StreExamWaiting";

describe("examStartsAt", () => {
  it("uses the exam date and online window start in IST", () => {
    const at = examStartsAt({ code: "STRE2026", exam_date: "2027-01-31", exam_time: "", online_window_start: "10:00:00" });
    expect(at?.toISOString()).toBe("2027-01-31T04:30:00.000Z");
  });
  it("accepts HH:MM and returns null without a date", () => {
    expect(examStartsAt({ code: "", exam_date: "2027-01-31", exam_time: "", online_window_start: "09:30" })?.toISOString()).toBe("2027-01-31T04:00:00.000Z");
    expect(examStartsAt({ code: "", exam_date: "", exam_time: "" })).toBeNull();
    expect(examStartsAt(null)).toBeNull();
  });
});
