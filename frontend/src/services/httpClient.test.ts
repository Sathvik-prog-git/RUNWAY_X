import { describe, expect, it, vi, beforeEach } from "vitest";
import { apiRequest, ApiError, setCsrfToken } from "./httpClient";

describe("httpClient", () => {
  beforeEach(() => {
    setCsrfToken(null);
    vi.restoreAllMocks();
  });

  it("attaches CSRF header on unsafe methods", async () => {
    setCsrfToken("csrf-abc");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), { status: 200, headers: { "Content-Type": "application/json" } })
    );
    await apiRequest("/transactions", { method: "POST", body: JSON.stringify({ test: 1 }) });
    const [, opts] = fetchMock.mock.calls[0];
    expect((opts?.headers as Headers).get("X-CSRF-Token")).toBe("csrf-abc");
    expect(opts?.credentials).toBe("same-origin");
  });

  it("parses FastAPI structured 422 errors cleanly", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ detail: [{ loc: ["body", "amount"], msg: "Input should be greater than 0" }] }),
        { status: 422, headers: { "Content-Type": "application/json" } }
      )
    );
    await expect(apiRequest("/transactions", { method: "POST" })).rejects.toMatchObject({
      name: ApiError.name,
      status: 422,
      fieldErrors: { amount: "Input should be greater than 0" },
    });
  });
});
