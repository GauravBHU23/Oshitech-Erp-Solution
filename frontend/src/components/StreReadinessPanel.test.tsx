import { describe, expect, it } from "vitest";
import { daysUntil } from "./StreReadinessPanel";

describe("daysUntil", () => {
  it("counts IST calendar days to the exam", () => {
    expect(daysUntil("2027-01-31T10:00:00+05:30", "2026-12-23T15:48:00+05:30")).toBe(39);
    expect(daysUntil("2026-12-23T10:00:00+05:30", "2026-12-23T08:00:00+05:30")).toBe(0);
  });
});
