import { describe, expect, it } from "vitest";
import { parseAmount, parseDate, parseTransactionsCsv } from "./csvImport.js";

describe("csvImport", () => {
  it("parses INR amounts and valid dates", () => {
    expect(parseAmount("₹3,25,000")).toBe(325000);
    expect(parseAmount("Rs. 1,200.50")).toBe(1200.5);
    expect(parseAmount("-50")).toBeNull();
    expect(parseDate("2026-11-03")).toBe("2026-11-03");
    expect(parseDate("14/10/2026")).toBe("2026-10-14");
    expect(parseDate("2026-13-45")).toBeNull();
  });

  it("parses valid CSV rows and catches duplicates / invalid entries", () => {
    const csv = [
      "transaction_id,party,type,amount,invoice_date,due_date,payment_date,status",
      'INV-1,"Orion, Ltd",Incoming,"₹1,50,000",2026-11-01,2026-12-01,,Pending',
      "INV-1,Dup Co,Incoming,1000,2026-11-01,2026-12-01,,",
      "INV-2,Bad Date,Incoming,1000,2026-11-10,2026-11-01,,",
    ].join("\n");
    const result = parseTransactionsCsv(csv, new Set(), "2026-11-15");
    expect(result.fatal).toBeNull();
    expect(result.rows).toHaveLength(1);
    expect((result.rows[0] as { party: string }).party).toBe("Orion, Ltd");
    expect(result.errors).toHaveLength(2);
  });
});
