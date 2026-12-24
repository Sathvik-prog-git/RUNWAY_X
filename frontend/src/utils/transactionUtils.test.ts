import { describe, expect, it } from "vitest";
import {
  daysBetween,
  deriveStatus,
  filterTransactions,
  formatINRCompact,
  summarize,
} from "./transactionUtils.js";

describe("transactionUtils", () => {
  it("formats compact INR values in lakh and crore", () => {
    expect(formatINRCompact(95000)).toBe("₹95,000");
    expect(formatINRCompact(1250000)).toBe("₹12.5 L");
    expect(formatINRCompact(25000000)).toBe("₹2.50 Cr");
  });

  it("derives status accurately from paymentDate and dueDate", () => {
    expect(deriveStatus({ paymentDate: "2026-10-01", dueDate: "2026-09-01" }, "2026-11-01")).toBe("Paid");
    expect(deriveStatus({ paymentDate: null, dueDate: "2026-10-15" }, "2026-11-01")).toBe("Overdue");
    expect(deriveStatus({ paymentDate: null, dueDate: "2026-12-01" }, "2026-11-01")).toBe("Pending");
  });

  it("calculates day differences and summaries", () => {
    expect(daysBetween("2026-11-01", "2026-11-11")).toBe(10);
    const list = [
      { transactionId: "INV-1", party: "Acme", type: "Incoming", amount: 5000, invoiceDate: "2026-10-01", status: "Pending" },
      { transactionId: "BILL-1", party: "Steel", type: "Outgoing", amount: 2000, invoiceDate: "2026-10-05", status: "Overdue" },
    ];
    expect(summarize(list)).toEqual({
      total: { count: 2 },
      incoming: { count: 1, amount: 5000 },
      outgoing: { count: 1, amount: 2000 },
      overdue: { count: 1, amount: 2000 },
    });
    expect(filterTransactions(list, { search: "acme", type: "All", status: "All", from: "", to: "" })).toHaveLength(1);
  });
});
