import { describe, expect, it } from "vitest";
import { buildFeedbackComments } from "./StreExamFeedback";

describe("buildFeedbackComments", () => {
  it("joins picked notes and the typed text", () => {
    expect(buildFeedbackComments(["Time was short"], " Good paper ")).toBe("Quick notes: Time was short\n\nGood paper");
  });
  it("is empty when nothing was given", () => {
    expect(buildFeedbackComments([], "  ")).toBe("");
  });
});
