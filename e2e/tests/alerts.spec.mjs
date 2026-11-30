// Evening alerts, end to end: a member saves a rule, makes a list, adds an
// alert for the two, pauses it and deletes it. Real API, real Firestore
// emulator. The evening check itself is covered by the backend's tests.
import { test, expect } from "@playwright/test";
import { register, freshEmail, failOnPageErrors } from "./helpers.mjs";

test("add an evening alert for a saved rule on a list, pause it, delete it", async ({ page }) => {
  const noErrors = failOnPageErrors(page);
  await register(page, freshEmail("alert"));

  await page.goto("/dashboard");
  await page.getByText("Own rule", { exact: true }).click();
  await page.getByRole("button", { name: "Save as…" }).click();
  await page.getByLabel("Rule name").fill("My rule");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Saved as “My rule”.")).toBeVisible();

  await page.goto("/scan");
  await page.getByRole("button", { name: "Make a list of your own stocks" }).click();
  await page.getByLabel("Name").fill("Pair");
  await page.getByLabel(/Stocks, separated/).fill("AAPL, MSFT");
  await page.getByRole("button", { name: "Save list" }).click();

  const section = page.getByRole("region", { name: "Evening alerts" });
  await expect(section).toContainText("It is not advice");
  await page.getByLabel("What to scan").selectOption({ label: "saved rule: My rule" });
  await section.getByRole("button", { name: "Alert me on “My rule” for “Pair”" }).click();
  const row = section.getByTestId("alert-row");
  await expect(row).toContainText("“My rule” on “Pair”");
  await expect(row).toContainText("Not checked yet");

  // Kept on the server: a reload shows it.
  await page.reload();
  await expect(row).toContainText("“My rule” on “Pair”");
  await row.getByRole("button", { name: "Pause" }).click();
  await expect(row).toContainText("paused");
  await row.getByRole("button", { name: "Delete alert" }).click();
  await row.getByRole("button", { name: "Delete it for good" }).click();
  await expect(section.getByTestId("alert-row")).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("region", { name: "Evening alerts" })).toContainText("choose a saved rule");
  await expect(page.getByTestId("alert-row")).toHaveCount(0);
  noErrors();
});
