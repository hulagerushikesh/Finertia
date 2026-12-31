// Compare two rules (brief 2026-12-31-compare-two-rules, AC14, AC26, AC29,
// AC30): keep one scorecard, change the rule, run it and press Scorecard
// again, and the two cards sit side by side.
//
// The backtests are real (seeded prices, the switched-on API). The two
// scorecard jobs are answered with page.route fixtures: a comparison needs two
// validations and this API allows a free account one a month (team lead's
// ruling 2; the real job stays covered by rule-scorecard.spec.mjs). The
// fixtures are shaped as the job returns them; their figures are made up
// except where they come from courseFigures.json.
import { readFileSync } from "node:fs";
import { test, expect } from "@playwright/test";
import { register, runBacktest, freshEmail } from "../helpers.mjs";

const FIG = JSON.parse(readFileSync(new URL("../../../frontend/src/lib/courseFigures.json", import.meta.url), "utf8"));
const TICKER = "RELIANCE.NS";

const line = (s, universe, title, extra = {}) => ({
  universe,
  universe_title: title,
  universe_as_of: "2026-12-01",
  beats_holding: s.beats_holding,
  tested_against_holding: s.tested_against_holding,
  ran: s.ran,
  skipped: s.skipped,
  unpriced: 0,
  expected_by_chance: s.expected_by_chance,
  survives_correction: s.survives_correction,
  ...extra,
});

/** A finished scorecard result for `key`'s figures, on whatever set-up was sent. */
function card(key, body) {
  const S = FIG.rules[key];
  const base = FIG.rules.sma200; // rsi_fast has no validation or scans: borrowed, made up for this test.
  const v = S.validation || { ...base.validation, passed: 2, badge: "Mixed" };
  return {
    ticker: body.ticker,
    start: body.start,
    end: body.end,
    strategy: "rules",
    rule: body.rule,
    holding: { rule_total_return: S.total_return, holding_total_return: FIG.holding_total_return, trades: S.trades },
    verdict: { passed: v.passed, counted: v.counted, badge: v.badge, checks: v.checks, earlier: v.earlier, later: v.later },
    today: line(S.today || base.today, "nifty50", "Nifty 50"),
    members: line(S.members || base.members, "nifty50_history", "Nifty 50, members at the time", { unpriced: 2 }),
    cost: S.cost,
    duration_ms: 1000,
  };
}

/**
 * Answer POST /jobs/scorecard and its GET /jobs/{id} poll. The first job is
 * the 200-day card, the second the 2-day RSI card. Returns the list of
 * scorecard POST bodies.
 */
async function fakeScorecardJobs(page) {
  const posts = [];
  const results = {};
  const cors = (req) => ({
    "access-control-allow-origin": req.headers().origin || "*",
    "access-control-allow-headers": "authorization, content-type",
    "access-control-allow-methods": "GET, POST, OPTIONS",
  });
  await page.route("**/api/v1/jobs/scorecard", async (route) => {
    const req = route.request();
    if (req.method() === "OPTIONS") return route.fulfill({ status: 204, headers: cors(req) });
    const body = req.postDataJSON();
    posts.push(body);
    const id = `cmp-${posts.length}`;
    results[id] = card(posts.length === 1 ? "sma200" : "rsi_fast", body);
    return route.fulfill({ status: 202, headers: cors(req), json: { id, kind: "scorecard", status: "queued" } });
  });
  await page.route(/\/api\/v1\/jobs\/cmp-\d+$/, async (route) => {
    const req = route.request();
    if (req.method() === "OPTIONS") return route.fulfill({ status: 204, headers: cors(req) });
    const id = req.url().split("/").pop();
    return route.fulfill({ headers: cors(req), json: { id, kind: "scorecard", status: "done", result: results[id] } });
  });
  return posts;
}

/** Every request to a validation or scan job, which a comparison must never send. */
function watchOtherJobs(page) {
  const sent = [];
  page.on("request", (r) => {
    if (r.method() === "POST" && /\/api\/v1\/jobs\/(validate|scan|portfolio-validate)/.test(r.url())) sent.push(r.url());
  });
  return sent;
}

function failOnErrors(page) {
  const errors = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("console", (m) => m.type() === "error" && errors.push(`console: ${m.text()}`));
  return () => expect(errors, "page and console errors").toEqual([]);
}

/** The course's 200-day set-up, then the 200-day rule's own days changed to `days`. */
async function setDays(page, days) {
  for (const side of ["Entry", "Exit"]) {
    const box = page.getByLabel(`${side} condition 1 right: days`);
    await box.fill(String(days));
  }
}

async function horizontalOverflow(page) {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

/** Elements inside `locator` whose right edge runs past it or past the screen. */
async function spill(locator) {
  return locator.evaluate((el) => {
    const right = Math.min(el.getBoundingClientRect().right, window.innerWidth);
    return [...el.querySelectorAll("*")]
      .filter((n) => n.getBoundingClientRect().right > right + 1)
      .map((n) => n.textContent.slice(0, 40));
  });
}

async function keepThenCompare(page) {
  const courseQuery = new URLSearchParams({
    ticker: FIG.ticker,
    start: FIG.start,
    end: FIG.end,
    strategy: "rules",
    cost_model: FIG.cost_model,
    slippage_bps: String(FIG.slippage_bps),
    rule: JSON.stringify(FIG.rules.sma200.rule),
    sizing: "fixed",
  });
  await page.goto(`/dashboard?${courseQuery}`);
  await runBacktest(page);
  await expect(page.locator("#main").getByRole("heading", { name: TICKER, exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Scorecard for this rule" }).click();
  await expect(page.getByTestId("scorecard-holding")).toContainText("₹3.04 lakh");
  await page.getByRole("button", { name: "Keep to compare" }).click();
  await expect(page.getByTestId("scorecard-kept")).toBeVisible();

  // The second rule: same stock, dates and costs, a different average.
  await setDays(page, 100);
  await runBacktest(page);
  const keptLine = page.getByTestId("kept-card-line");
  await expect(keptLine).toContainText("Price is above SMA (200 days)");
  await page.getByRole("button", { name: "Scorecard for this rule" }).click();
  const view = page.getByTestId("rule-comparison");
  await expect(view).toBeVisible();
  return { view, keptLine };
}

for (const vp of [
  { name: "1280 px", width: 1280, height: 800 },
  { name: "390 px", width: 390, height: 844 },
]) {
  test(`keep the 200-day card, run a second rule, and both show side by side at ${vp.name}`, async ({ page }) => {
    const noErrors = failOnErrors(page);
    await page.setViewportSize({ width: vp.width, height: vp.height });
    const posts = await fakeScorecardJobs(page);
    const otherJobs = watchOtherJobs(page);
    await register(page, freshEmail(`compare-${vp.width}`));

    const { view, keptLine } = await keepThenCompare(page);
    await expect(keptLine).toHaveCount(0);
    await expect(view.getByTestId("comparison-head-a")).toContainText(
      "Enter when Price is above SMA (200 days); exit when Price is below SMA (200 days).",
    );
    await expect(view.getByTestId("comparison-head-b")).toContainText("Price is above SMA (100 days)");
    await expect(view.getByTestId("comparison-holding-a")).toContainText("₹3.04 lakh");
    await expect(view.getByTestId("comparison-holding-b")).toContainText("₹0.94 lakh");
    await expect(view.getByTestId("comparison-past")).toHaveText(
      "These cards describe what each rule did on past prices. This is not a forecast and not advice, and it does not rate either rule.",
    );
    await expect(view).not.toContainText(/NaN|undefined/);

    // AC26: two scorecard jobs in all, each for its own rule; no validation or scan job.
    expect(posts).toHaveLength(2);
    expect(posts[0].rule.entry.all[0].right.n).toBe(200);
    expect(posts[1].rule.entry.all[0].right.n).toBe(100);
    expect(otherJobs).toEqual([]);

    // AC29: two columns on a wide screen; stacked, A then B, on a phone.
    const a = await view.getByTestId("comparison-holding-a").boundingBox();
    const b = await view.getByTestId("comparison-holding-b").boundingBox();
    if (vp.width >= 1280) {
      expect(Math.abs(a.y - b.y), "A and B on one row").toBeLessThan(2);
      expect(b.x).toBeGreaterThan(a.x + a.width - 1);
    } else {
      expect(b.y, "B under A").toBeGreaterThanOrEqual(a.y + a.height - 1);
      await expect(view.getByTestId("comparison-holding-a")).toContainText("Kept rule");
      await expect(view.getByTestId("comparison-holding-b")).toContainText("This run's rule");
    }

    // AC30: no sideways scroll, nothing past the card's edge.
    await view.scrollIntoViewIfNeeded();
    expect(await horizontalOverflow(page), "with the comparison").toBeLessThanOrEqual(0);
    expect(await spill(view), "elements past the comparison's right edge").toEqual([]);
    // For a by-hand look: COMPARE_SHOTS=/some/dir saves compare-<width>.png there.
    if (process.env.COMPARE_SHOTS) await view.screenshot({ path: `${process.env.COMPARE_SHOTS}/compare-${vp.width}.png` });
    noErrors();
  });
}

test("at 390 px the kept line and the mismatch message cause no sideways scroll", async ({ page }) => {
  const noErrors = failOnErrors(page);
  await page.setViewportSize({ width: 390, height: 844 });
  const posts = await fakeScorecardJobs(page);
  await register(page, freshEmail("compare-mismatch"));
  const { view } = await keepThenCompare(page);
  await expect(view).toBeVisible();

  // Another start date: no columns, the message says why, the kept card stays.
  await page.locator("#cfg-start").fill("2016-01-01");
  await runBacktest(page);
  const keptLine = page.getByTestId("kept-card-line");
  await expect(keptLine).toBeVisible();
  expect(await horizontalOverflow(page), "with the kept line").toBeLessThanOrEqual(0);
  expect(await spill(keptLine), "kept line").toEqual([]);

  await page.getByRole("button", { name: "Scorecard for this rule" }).click();
  const msg = page.getByTestId("kept-mismatch");
  await expect(msg).toContainText("No comparison: the start date differs (kept 2015-01-01, this card 2016-01-01).");
  await expect(page.getByTestId("rule-comparison")).toHaveCount(0);
  expect(await horizontalOverflow(page), "with the mismatch message").toBeLessThanOrEqual(0);
  expect(await spill(msg), "mismatch message").toEqual([]);
  expect(posts).toHaveLength(3);
  noErrors();
});
