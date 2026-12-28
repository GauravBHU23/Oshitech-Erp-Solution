import { describe, expect, it } from "vitest";
import { buildProjectMessage, isValidPhone } from "./ProjectEnquiryForm";

describe("ProjectEnquiryForm helpers", () => {
  it("accepts the same phone formats as the backend", () => {
    expect(isValidPhone("9876543210")).toBe(true);
    expect(isValidPhone("+91 98765-43210")).toBe(true);
    expect(isValidPhone("0542 2368")).toBe(true);
    expect(isValidPhone("12345")).toBe(false);
    expect(isValidPhone("(987) 654.3210")).toBe(false);
  });

  it("puts every answer into the message the team reads", () => {
    const message = buildProjectMessage({
      name: "Ravi", organisation: " Ravi Traders ", email: "r@example.com", phone: "9876543210",
      orgType: "Shop / retail", projectType: "A new ERP built for us", users: "Under 50",
      timeline: "1 to 3 months", budget: "", details: " Billing and stock for two shops. ",
    }, ["Sales, billing & GST", "Inventory & stock"]);
    expect(message).toContain("Organisation: Ravi Traders");
    expect(message).toContain("Modules needed: Sales, billing & GST, Inventory & stock");
    expect(message).toContain("Budget: Not given");
    expect(message.endsWith("Billing and stock for two shops.")).toBe(true);
    expect(message.length).toBeLessThan(4000);
  });
});
