// Watchlists, end to end: a member makes a list of two seeded stocks, scans
// it, edits it, and deletes it. Real API, real Firestore emulator.
import { test, expect } from "@playwright/test";
import { register, freshEmail, failOnPageErrors } from "./helpers.mjs";

test("make a watchlist, scan it, edit it, delete it", async ({ page }) => {
  const noErrors = failOnPageErrors(page);
  await register(page, freshEmail("watch"));
  await page.goto("/scan");

  await page.getByRole("button", { name: "Make a list of your own stocks" }).click();
  await page.getByLabel("Name").fill("Two big ones");
  await page.getByLabel(/Stocks, separated/).fill("RELIANCE, aapl");
  await page.getByRole("button", { name: "Save list" }).click();
  // The server names the stock it does not track and suggests the NSE symbol.
  await expect(page.getByRole("alert")).toContainText("RELIANCE (did you mean RELIANCE.NS?)");

  await page.getByLabel(/Stocks, separated/).fill("aapl, msft");
  await page.getByRole("button", { name: "Save list" }).click();
  const chip = page.getByRole("button", { name: /Two big ones/ });
  await expect(chip).toHaveAttribute("aria-pressed", "true");

  // A scan runs as a queued job (backend/jobs.py); the suite's API uses the thread queue.
  const sent = page.waitForRequest((r) => r.url().endsWith("/api/v1/jobs/scan") && r.method() === "POST");
  await page.getByRole("button", { name: "Run scan" }).click();
  expect((await sent).postDataJSON()).toMatchObject({ universe: "watchlist" });
  await expect(page.getByText(/Two big ones · 2 stocks/)).toBeVisible();
  await expect(page.getByText(/You chose these stocks/)).toBeVisible();
  await expect(page.getByTestId("scan-row")).toHaveCount(2);

  // Kept on the server: a reload shows it.
  await page.reload();
  await page.getByRole("button", { name: /Two big ones · 2/ }).click();
  await page.getByRole("button", { name: "Edit this list" }).click();
  await page.getByLabel(/Stocks, separated/).fill("MSFT");
  await page.getByRole("button", { name: "Save list" }).click();
  await expect(page.getByRole("button", { name: /Two big ones · 1/ })).toBeVisible();

  await page.getByRole("button", { name: "Edit this list" }).click();
  await page.getByRole("button", { name: "Delete list" }).click();
  await page.getByRole("button", { name: "Delete it for good" }).click();
  await expect(page.getByRole("button", { name: /Two big ones/ })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("button", { name: "Make a list of your own stocks" })).toBeVisible();
  noErrors();
});
