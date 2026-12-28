import { describe, expect, it } from "vitest";
import { joinTime, splitTime } from "./TimeInput";

describe("TimeInput helpers", () => {
  it("splits 24-hour values into 12-hour parts", () => {
    expect(splitTime("10:00:00")).toEqual({ hour: 10, minute: "00", period: "AM" });
    expect(splitTime("12:30")).toEqual({ hour: 12, minute: "30", period: "PM" });
    expect(splitTime("00:15")).toEqual({ hour: 12, minute: "15", period: "AM" });
    expect(splitTime("18:45")).toEqual({ hour: 6, minute: "45", period: "PM" });
    expect(splitTime("")).toBeNull();
  });
  it("joins 12-hour parts back into 24-hour values", () => {
    expect(joinTime(12, "00", "AM")).toBe("00:00");
    expect(joinTime(12, "30", "PM")).toBe("12:30");
    expect(joinTime(6, "45", "PM")).toBe("18:45");
    expect(joinTime(9, "05", "AM")).toBe("09:05");
  });
});
