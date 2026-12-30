// The rule scorecard (brief 2026-12-30-rule-scorecard, AC30 and AC31): one
// click on a single-stock run of an Indian stock queues the backtest, the
// validation and both Nifty 50 scans, and the finished card fills in. Prices
// are the synthetic ones backend/scripts/seed_e2e.py writes for every stock in
// both lists, so no run reaches Yahoo.
//
// In the switched-on project because a scorecard costs one validation: the
// default API allows free accounts none, this one allows one a month. Each
// test registers its own account, so each has that one validation, a CI retry
// starts clean, and the seeded member (whose plan admin.spec changes) is left
// alone.
import { test, expect } from "@playwright/test";
import { register, runBacktest, freshEmail } from "../helpers.mjs";

const TICKER = "RELIANCE.NS";
// Two scans of about fifty stocks each, plus the validation, on the API's
// thread queue.
const CARD_TIMEOUT = 240_000;

/** Fail on uncaught page errors and on anything logged as a console error. */
function failOnErrors(page) {
  const errors = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("console", (m) => m.type() === "error" && errors.push(`console: ${m.text()}`));
  return () => expect(errors, "page and console errors").toEqual([]);
}

async function runIndianStock(page) {
  const ticker = page.getByLabel("Ticker");
  await ticker.fill(TICKER);
  // Close the suggestion list so it does not cover the panel.
  await ticker.press("Escape");
  await runBacktest(page);
  await expect(page.locator("#main").getByRole("heading", { name: TICKER, exact: true })).toBeVisible();
}

async function openScorecard(page) {
  await page.getByRole("button", { name: "Scorecard for this rule" }).click();
  const card = page.getByTestId("rule-scorecard");
  await expect(card).toBeVisible();
  // Finished: the heading only exists on a done card (a failed one is role=alert).
  await expect(card.getByRole("heading", { name: new RegExp(`^${TICKER.replace(".", "\\.")} · `) })).toBeVisible({
    timeout: CARD_TIMEOUT,
  });
  return card;
}

async function horizontalOverflow(page) {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

test("a single-stock run on an Indian stock gets the finished scorecard", async ({ page }) => {
  test.setTimeout(CARD_TIMEOUT + 60_000);
  const noErrors = failOnErrors(page);
  await register(page, freshEmail("scorecard"));
  await runIndianStock(page);

  await expect(page.getByTestId("scorecard-cost-note")).toHaveText("Uses 1 validation and 1 run.");
  const card = await openScorecard(page);

  // The six lines: four about this stock, two about the rule across the lists.
  for (const id of [
    "scorecard-holding",
    "scorecard-validation",
    "scorecard-split",
    "scorecard-cost",
    "scorecard-today",
    "scorecard-members",
  ]) {
    await expect(card.getByTestId(id), id).toBeVisible();
  }
  await expect(card.getByTestId("scorecard-holding")).toContainText(/₹1 lakh became ₹\d+\.\d\d lakh with the rule/);
  await expect(card.getByTestId("scorecard-validation")).toContainText(/\d+ of \d+ checks passed/);
  await expect(card.getByTestId("scorecard-today")).toContainText(/Beat holding on \d+ of \d+; chance alone would give/);
  await expect(card.getByTestId("scorecard-members")).toContainText(/Beat holding on \d+ of \d+; chance alone would give/);
  // Both lists were scanned on seeded prices: each tested a real number of stocks.
  for (const id of ["scorecard-today", "scorecard-members"]) {
    const text = await card.getByTestId(id).innerText();
    const tested = Number(text.match(/Beat holding on \d+ of (\d+)/)[1]);
    expect(tested, `${id} stocks tested`).toBeGreaterThan(0);
  }
  // Never a half-filled card.
  await expect(card).not.toContainText(/NaN|undefined/);
  await expect(card.getByRole("alert")).toHaveCount(0);

  // AC30 at 1280 px (the project's desktop viewport).
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0);
  noErrors();
});

test("at 390 px the scorecard button, its cost note and the card cause no sideways scroll", async ({ page }) => {
  test.setTimeout(CARD_TIMEOUT + 60_000);
  const noErrors = failOnErrors(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await register(page, freshEmail("scorecard-phone"));
  await runIndianStock(page);

  await expect(page.getByRole("button", { name: "Scorecard for this rule" })).toBeVisible();
  await expect(page.getByTestId("scorecard-cost-note")).toBeVisible();
  expect(await horizontalOverflow(page), "with the button and cost note").toBeLessThanOrEqual(0);

  const card = await openScorecard(page);
  await card.scrollIntoViewIfNeeded();
  expect(await horizontalOverflow(page), "with the finished card").toBeLessThanOrEqual(0);
  // Nothing in the card runs past its own right edge or the screen's.
  const spill = await card.evaluate((el) => {
    const right = Math.min(el.getBoundingClientRect().right, window.innerWidth);
    return [...el.querySelectorAll("*")]
      .filter((n) => n.getBoundingClientRect().right > right + 1)
      .map((n) => n.textContent.slice(0, 40));
  });
  expect(spill, "elements past the card's right edge").toEqual([]);
  noErrors();
});
