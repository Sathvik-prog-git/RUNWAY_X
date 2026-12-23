import { expect, test } from "@playwright/test";

test.describe("RUNWAY X core flows", () => {
  test("redirects unauthenticated visitors to login", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
  });

  test("registers a new company, manages a transaction, and views cash-flow forecast", async ({ page }) => {
    const email = `e2e-${Date.now()}@example.com`;
    await page.goto("/register");
    await page.getByLabel(/full name/i).fill("E2E Owner");
    await page.getByLabel(/company name/i).fill("E2E Precision Pvt Ltd");
    await page.getByLabel(/email/i).fill(email);
    await page.getByLabel(/phone/i).fill("9876543210");
    await page.getByLabel(/^password/i).fill("Str0ng!RunwayPass");
    await page.getByLabel(/confirm password/i).fill("Str0ng!RunwayPass");
    await page.getByRole("button", { name: /create account/i }).click();

    await expect(page).toHaveURL(/\/$/);
    await page.getByRole("link", { name: /transactions/i }).first().click();
    await expect(page.getByRole("heading", { name: /transactions/i })).toBeVisible();

    await page.getByRole("button", { name: /add transaction/i }).click();
    await page.getByLabel(/transaction id/i).fill("INV-E2E-1");
    await page.getByLabel(/customer \/ supplier/i).fill("Test Buyer");
    await page.getByLabel(/amount/i).fill("250000");
    await page.getByRole("button", { name: /create transaction/i }).click();
    await expect(page.getByText("INV-E2E-1")).toBeVisible();

    await page.getByRole("link", { name: /cash flow/i }).first().click();
    await expect(page.getByRole("heading", { name: /cash flow & runway/i })).toBeVisible();
  });
});
