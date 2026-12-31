/**
 * The rule's scorecard (brief 2026-12-30-rule-scorecard, group B). The card is
 * fed a finished job result shaped as the API contract states; the reference
 * one is built from courseFigures.json, the figures the course quotes.
 */
import React from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import RuleScorecard, {
  isCompleteScorecard, scanLineText, costText, RuleComparison, KeptCardLine, KeptMismatch,
} from "./RuleScorecard";
import FIG from "../lib/courseFigures.json";
import { REFERENCE, RSI_FAST, COURSE_CFG, RSI_FAST_CFG } from "../test/scorecardFixture";
import { ruleInWords } from "../lib/ruleWords";

const S = FIG.rules.sma200;

const done = (result = REFERENCE) => ({ status: "done", result });
const show = (state, props = {}) =>
  render(
    <MemoryRouter>
      <RuleScorecard state={state} {...props} />
    </MemoryRouter>,
  );
const text = (id) => screen.getByTestId(id).textContent.replace(/\s+/g, " ");

describe("RuleScorecard — the lines (AC6, AC28)", () => {
  it("reads the Lesson 5 column for Reliance and the 200-day rule", () => {
    show(done());
    expect(text("scorecard-holding")).toContain("₹1 lakh became ₹3.04 lakh with the rule over 74 trades");
    expect(text("scorecard-holding")).toContain("holding the stock, it became ₹6.35 lakh");
    expect(text("scorecard-validation")).toContain("1 of 5 checks passed");
    expect(within(screen.getByTestId("scorecard-validation")).getByText("Not proven")).toBeInTheDocument();
    expect(text("scorecard-split")).toContain("+205.6% → −0.7%");
    expect(text("scorecard-today")).toContain("Beat holding on 1 of 50; chance alone would give about 2.5.");
    expect(text("scorecard-members")).toContain("Beat holding on 0 of 70; chance alone would give about 3.5.");
    expect(text("scorecard-cost")).toContain("Assumes 13 bps a side and breaks even at 162 bps: 12.4× headroom.");
  });

  it("names every check the validation counted", () => {
    show(done());
    const checks = within(screen.getByRole("list", { name: "Checks" }));
    for (const name of Object.keys(S.validation.checks)) expect(checks.getByText(name)).toBeInTheDocument();
  });
});

describe("RuleScorecard — scan lines (AC7)", () => {
  it("uses tested_against_holding, not ran, for the 'of'", () => {
    // members: 74 ran, 70 tested.
    expect(REFERENCE.members.ran).not.toBe(REFERENCE.members.tested_against_holding);
    expect(scanLineText(REFERENCE.members)).toContain("0 of 70");
    expect(scanLineText(REFERENCE.members)).not.toContain(`of ${REFERENCE.members.ran}`);
  });

  it("says how many survive correction, and how many could not be priced when above 0", () => {
    const s = { ...REFERENCE.members, beats_holding: 6, survives_correction: 2, unpriced: 3 };
    expect(scanLineText(s)).toBe(
      "Beat holding on 6 of 70; chance alone would give about 3.5. 2 still stand after correcting for testing 70 at once. 3 stocks could not be priced.",
    );
    expect(scanLineText(REFERENCE.today)).toContain("None stands after correcting for testing 50 at once.");
    expect(scanLineText(REFERENCE.today)).not.toMatch(/could not be priced/);
    expect(scanLineText({ ...REFERENCE.today, expected_by_chance: 0.4 })).toContain("less than one");
  });
});

describe("RuleScorecard — labels (AC8)", () => {
  it("puts holding, validation, split and cost under this stock, the scans under the rule across the Nifty 50", () => {
    show(done());
    const stock = within(screen.getByTestId("scorecard-stock"));
    expect(stock.getByText("About RELIANCE.NS")).toBeInTheDocument();
    for (const id of ["scorecard-holding", "scorecard-validation", "scorecard-split", "scorecard-cost"]) {
      expect(stock.getByTestId(id)).toBeInTheDocument();
    }
    const scans = within(screen.getByTestId("scorecard-scans"));
    expect(scans.getByText("The rule across the Nifty 50")).toBeInTheDocument();
    expect(scans.getByTestId("scorecard-today")).toBeInTheDocument();
    expect(scans.getByTestId("scorecard-members")).toBeInTheDocument();
    expect(scans.getByText(/describe the rule across the list, not RELIANCE\.NS/)).toBeInTheDocument();
  });

  it("keeps the Nifty 50 label for a stock that is not in the list", () => {
    show(done({ ...REFERENCE, ticker: "IRCTC.BO" }));
    expect(text("scorecard-scans")).toContain("The rule across the Nifty 50");
    expect(text("scorecard-scans")).toContain("whether or not IRCTC.BO is in it");
  });

  it("says the scans use stored prices and how many rows were skipped", () => {
    show(done({ ...REFERENCE, members: { ...REFERENCE.members, unpriced: 3 } }));
    expect(text("scorecard-stored")).toContain("stored nightly prices");
    expect(text("scorecard-stored")).toContain("8 rows were skipped, 3 of them because no stored prices exist");
  });
});

describe("RuleScorecard — no rating, no advice (AC9)", () => {
  it("says it describes the past and is not a forecast or advice", () => {
    show(done());
    expect(text("scorecard-past")).toMatch(/describes what the rule did on past prices/);
    expect(text("scorecard-past")).toMatch(/not a forecast and not advice/);
  });

  it("has no score, grade, ranking or call to trade beyond the validation badge", () => {
    show(done());
    // The disclaimer is the only place "forecast"/"advice" may appear, negated.
    const body = screen
      .getByTestId("rule-scorecard")
      .textContent.replace(screen.getByTestId("scorecard-past").textContent, "");
    for (const re of [
      /\bscore\b/i, /\bgrade\b/i, /\bbest\b/i, /\brank/i, /\bpass(ed)? overall\b/i, /\bfail(ed)?\b/i,
      /\bgood rule\b/i, /\bwinner\b/i, /\brecommend/i, /\bpredict/i, /\bforecast/i, /\badvice\b/i,
      /\b(buy|sell) (now|today|this)\b/i, /\bwill (rise|fall|beat|outperform)\b/i, /\bsure[- ]?shot\b/i,
    ]) {
      expect(body).not.toMatch(re);
    }
    // One badge only: the validation's own.
    expect(screen.getAllByText(/^(Holds up|Mixed|Not proven|Nothing to judge)$/)).toHaveLength(1);
  });
});

describe("RuleScorecard — cost statuses (AC10)", () => {
  it("unprofitable: says the rule loses before costs, and prints no headroom", () => {
    const cost = { assumed: 0.001312, breakeven: 0, headroom: null, status: "unprofitable" };
    show(done({ ...REFERENCE, cost }));
    expect(text("scorecard-cost")).toContain("loses money before any cost is charged");
    expect(text("scorecard-cost")).not.toMatch(/×|NaN|null|undefined/);
  });

  it("no_trades: says the rule never trades, and prints no headroom", () => {
    const cost = { assumed: 0.001312, breakeven: null, headroom: null, status: "no_trades" };
    show(done({ ...REFERENCE, cost }));
    expect(text("scorecard-cost")).toContain("never trades in this period");
    expect(text("scorecard-cost")).not.toMatch(/×|NaN|null|undefined/);
    expect(costText(cost)).not.toMatch(/\d/);
  });

  it("an earlier or later part that could not be measured never prints NaN", () => {
    show(done({ ...REFERENCE, verdict: { ...REFERENCE.verdict, earlier: null, later: null } }));
    expect(text("scorecard-split")).toBe("Earlier part → later partnot measured → not measured");
  });
});

describe("RuleScorecard — links (AC12)", () => {
  it("the holding and cost lines lead to the Results tab", async () => {
    const onOpenResults = vi.fn();
    show(done(), { onOpenResults });
    await userEvent.click(within(screen.getByTestId("scorecard-holding")).getByRole("button"));
    await userEvent.click(within(screen.getByTestId("scorecard-cost")).getByRole("button"));
    expect(onOpenResults).toHaveBeenCalledTimes(2);
  });

  it("offers Scan with this set-up without running it", () => {
    show(done(), { scanTo: { pathname: "/scan", state: { params: {} } } });
    expect(screen.getByRole("link", { name: "Open Scan with this set-up" })).toHaveAttribute("href", "/scan");
  });
});

describe("RuleScorecard — waiting and failure (AC5, edge cases)", () => {
  it("queued says waiting in line; running says working", () => {
    const { rerender } = show({ status: "queued" });
    expect(screen.getByRole("status")).toHaveTextContent(/Waiting in line/);
    rerender(<MemoryRouter><RuleScorecard state={{ status: "running" }} /></MemoryRouter>);
    expect(screen.getByRole("status")).toHaveTextContent(/^Working/);
  });

  it("a done state with no result yet shows the working state, never a half card", () => {
    expect(() => show({ status: "done" })).not.toThrow();
    expect(screen.getByTestId("rule-scorecard")).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByTestId("scorecard-holding")).toBeNull();
  });

  it("a failure shows the server's message and a retry", async () => {
    const onRetry = vi.fn();
    show({ status: "error", error: { message: "No stored prices for this index and range yet.", status: 503 } }, { onRetry });
    expect(screen.getByRole("alert")).toHaveTextContent("No stored prices for this index and range yet.");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("a 402 sends to the limits instead of a retry", () => {
    show({ status: "error", error: { message: "You have used your 10 validations for this month.", status: 402 } });
    expect(screen.getByRole("link", { name: "See the limits" })).toHaveAttribute("href", "/limits");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("knows a complete result from one missing a number", () => {
    expect(isCompleteScorecard(REFERENCE)).toBe(true);
    expect(isCompleteScorecard({})).toBe(false);
    expect(isCompleteScorecard(null)).toBe(false);
    expect(isCompleteScorecard({ ...REFERENCE, members: { ...REFERENCE.members, beats_holding: undefined } })).toBe(false);
    expect(isCompleteScorecard({ ...REFERENCE, cost: { ...REFERENCE.cost, headroom: null } })).toBe(false);
    expect(isCompleteScorecard({ ...REFERENCE, cost: { status: "no_trades", assumed: 0.001, breakeven: null, headroom: null } })).toBe(true);
  });
});

/* ---- Compare two rules (brief 2026-12-31-compare-two-rules) ---- */

const A = { result: REFERENCE, cfg: COURSE_CFG };
const B = { result: RSI_FAST, cfg: RSI_FAST_CFG };
const compare = (kept = A, current = B, props = {}) =>
  render(
    <MemoryRouter>
      <RuleComparison
        kept={kept}
        current={current}
        words={{ a: ruleInWords(kept.cfg), b: ruleInWords(current.cfg) }}
        onRemoveKept={() => {}}
        {...props}
      />
    </MemoryRouter>,
  );
const cell = (line, side) => screen.getByTestId(`comparison-${line}-${side}`).textContent.replace(/\s+/g, " ");
const LINES = ["holding", "validation", "split", "cost", "today", "members"];

describe("Keep to compare on one card (AC1, AC2)", () => {
  it("a finished card offers it; waiting, running and failed ones do not", () => {
    const onKeep = vi.fn();
    const { rerender } = show(done(), { onKeep });
    expect(screen.getByRole("button", { name: "Keep to compare" })).toBeInTheDocument();
    for (const state of [{ status: "queued" }, { status: "running" }, { status: "done" }, { status: "error", error: { message: "x", status: 503 } }]) {
      rerender(<MemoryRouter><RuleScorecard state={state} onKeep={onKeep} /></MemoryRouter>);
      expect(screen.queryByRole("button", { name: "Keep to compare" })).toBeNull();
    }
  });

  it("a kept card is marked kept, with Remove kept card and no Keep", async () => {
    const onRemoveKept = vi.fn();
    show(done(), { kept: true, onRemoveKept, onKeep: vi.fn() });
    expect(screen.getByTestId("scorecard-kept")).toHaveTextContent("Kept to compare");
    expect(screen.queryByRole("button", { name: "Keep to compare" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Remove kept card" }));
    expect(onRemoveKept).toHaveBeenCalledOnce();
  });
});

describe("the comparison view (AC14, AC15, AC28)", () => {
  it("shows each line label once, with rule A and rule B, in the single card's order and groups", () => {
    compare();
    const view = screen.getByTestId("rule-comparison");
    const labels = [...view.querySelectorAll("li > p:first-child")].map((p) => p.textContent);
    expect(labels).toEqual([
      "Rule against holding", "Validation checks", "Earlier part → later part", "Cost headroom",
      "Today's Nifty 50", "Members at the time",
    ]);
    const stock = within(screen.getByTestId("comparison-stock"));
    expect(stock.getByText("About RELIANCE.NS")).toBeInTheDocument();
    for (const l of ["holding", "validation", "split", "cost"]) expect(stock.getByTestId(`comparison-${l}`)).toBeInTheDocument();
    const scans = within(screen.getByTestId("comparison-scans"));
    expect(scans.getByText("The rule across the Nifty 50")).toBeInTheDocument();
    for (const l of ["today", "members"]) expect(scans.getByTestId(`comparison-${l}`)).toBeInTheDocument();
  });

  it("reads the course's sourced figures for both rules", () => {
    compare();
    expect(cell("holding", "a")).toContain("₹3.04 lakh with the rule over 74 trades");
    expect(cell("holding", "b")).toContain("₹0.94 lakh with the rule over 221 trades");
    expect(cell("holding", "a")).toContain("it became ₹6.35 lakh");
    expect(cell("holding", "b")).toContain("it became ₹6.35 lakh");
    expect(cell("cost", "a")).toContain("12.4× headroom");
    expect(cell("cost", "b")).toContain("breaks even at 10 bps: 0.8× headroom");
  });

  it("heads each column with its rule in words (AC16)", () => {
    compare();
    expect(screen.getByTestId("comparison-head-a")).toHaveTextContent(
      "Enter when Price is above SMA (200 days); exit when Price is below SMA (200 days).",
    );
    expect(screen.getByTestId("comparison-head-b")).toHaveTextContent(
      "Enter when RSI (2 days) is below 10; exit when RSI (2 days) is above 70.",
    );
  });

  it("marks each value with its rule, for the stacked phone layout (AC29)", () => {
    compare();
    for (const l of LINES) {
      expect(cell(l, "a")).toMatch(/^Kept rule/);
      expect(cell(l, "b")).toMatch(/^This run's rule/);
    }
  });
});

describe("no rating in the comparison (AC18, AC19, AC20)", () => {
  const PAST =
    "These cards describe what each rule did on past prices. This is not a forecast and not advice, and it does not rate either rule.";

  it("says both cards describe the past and that neither is rated", () => {
    compare();
    expect(screen.getByTestId("comparison-past").textContent.replace(/\s+/g, " ")).toBe(PAST);
  });

  it("uses no ranking words or arrows outside that sentence, and shows no computed difference", () => {
    compare();
    const body = screen.getByTestId("rule-comparison").textContent.replace(/\s+/g, " ").replace(PAST, "");
    expect(body).not.toMatch(
      /\b(better|worse|best|worst|winner|wins|score|grade|rank|higher|lower|difference|outperform|recommend)\b/i,
    );
    expect(body).not.toMatch(/[▲▼↑↓]/);
    // No figure that is A minus B (₹3.04 − ₹0.94 = ₹2.10; 221 − 74 = 147).
    expect(body).not.toMatch(/2\.10|147 trades|11\.6×/);
    // Two badges, one per card, each the validation's own.
    expect(screen.getAllByText(/^(Holds up|Mixed|Not proven|Nothing to judge)$/)).toHaveLength(2);
  });

  /** A cell's elements and classes, ignoring the badge and check dots. */
  function skeleton(el) {
    const walk = (n) =>
      `<${n.tagName}${n.dataset.tone ? "" : ` ${n.className}`}>${[...n.children].map(walk).join("")}`;
    return walk(el).replace(/\s+/g, " ");
  }

  it("styles A and B alike on every line, whichever is larger; swapping swaps the text only", () => {
    const first = compare();
    const one = LINES.map((l) => [skeleton(screen.getByTestId(`comparison-${l}-a`)), skeleton(screen.getByTestId(`comparison-${l}-b`))]);
    const texts = LINES.map((l) => [cell(l, "a"), cell(l, "b")]);
    for (const [a, b] of one) expect(a).toBe(b.replace("This run's rule", "Kept rule"));
    first.unmount();

    compare(B, A);
    LINES.forEach((l, i) => {
      // Same structure and classes per line (the validation cell has the
      // same number of checks in both fixtures).
      expect(skeleton(screen.getByTestId(`comparison-${l}-a`))).toBe(one[i][0]);
      expect(cell(l, "a").replace("Kept rule", "")).toBe(texts[i][1].replace("This run's rule", ""));
      expect(cell(l, "b").replace("This run's rule", "")).toBe(texts[i][0].replace("Kept rule", ""));
    });
  });
});

describe("each column's own notes (AC21, AC22, edge cases)", () => {
  it("keeps each card's skipped and unpriced note", () => {
    compare();
    expect(cell("stored", "a")).toContain("8 rows were skipped.");
    expect(cell("stored", "b")).toContain("8 rows were skipped, 1 of them because no stored prices exist.");
  });

  it("has no Results tab or Scan links", () => {
    compare();
    const view = screen.getByTestId("rule-comparison");
    expect(within(view).queryByText(/See it on the Results tab|See Cost tolerance|Open Scan/)).toBeNull();
    expect(within(view).queryAllByRole("link")).toHaveLength(0);
  });

  it("an unprofitable or no-trade cost, or an unmeasured split, reads in its own column only", () => {
    const b = {
      ...B,
      result: {
        ...RSI_FAST,
        cost: { assumed: 0.001312, breakeven: null, headroom: null, status: "no_trades" },
        verdict: { ...RSI_FAST.verdict, earlier: null, later: null },
      },
    };
    compare(A, b);
    expect(cell("cost", "b")).toContain("never trades in this period");
    expect(cell("cost", "a")).toContain("12.4× headroom");
    expect(cell("split", "b")).toContain("not measured → not measured");
    expect(cell("split", "a")).not.toContain("not measured");
    expect(screen.getByTestId("rule-comparison").textContent).not.toMatch(/NaN|undefined|null/);
  });

  it("removes the kept card from the view on request", async () => {
    const onRemoveKept = vi.fn();
    compare(A, B, { onRemoveKept });
    await userEvent.click(screen.getByRole("button", { name: "Remove kept card" }));
    expect(onRemoveKept).toHaveBeenCalledOnce();
  });
});

describe("the kept line and the mismatch message (AC4, AC12)", () => {
  it("the line names the kept stock and rule in words", () => {
    render(<KeptCardLine kept={A} words={ruleInWords(A.cfg)} onRemoveKept={() => {}} />);
    expect(screen.getByTestId("kept-card-line")).toHaveTextContent(
      "Kept to compare: RELIANCE.NS, 2015-01-01 → 2024-12-31. Enter when Price is above SMA (200 days)",
    );
    expect(screen.getByRole("button", { name: "Remove kept card" })).toBeInTheDocument();
  });

  it("the mismatch message carries its text and Remove kept card", () => {
    render(<KeptMismatch text="No comparison: x." onRemoveKept={() => {}} />);
    expect(screen.getByTestId("kept-mismatch")).toHaveTextContent("No comparison: x.");
    expect(screen.getByRole("button", { name: "Remove kept card" })).toBeInTheDocument();
  });
});
