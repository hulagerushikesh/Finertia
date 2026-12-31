/**
 * Whether two scorecards share a set-up (brief 2026-12-31-compare-two-rules,
 * AC9–AC12). Each case changes one setting of the course set-up.
 */
import { describe, expect, it } from "vitest";
import { setupDifferences, sameSetup, mismatchText, longOnly } from "./sameSetup";
import { COURSE_CFG, RSI_FAST_CFG } from "../test/scorecardFixture";

const A = COURSE_CFG;
const names = (a, b) => setupDifferences(a, b).map((d) => d.name);

describe("the settings that must match (AC9)", () => {
  it("the course's two rules share a set-up", () => {
    expect(sameSetup(A, RSI_FAST_CFG)).toBe(true);
  });

  it.each([
    ["ticker", "TCS.NS", "the stock"],
    ["start", "2016-01-01", "the start date"],
    ["end", "2023-12-31", "the end date"],
    ["cost_model", "india", "the cost model"],
    ["sizing", "vol_target", "the position sizing"],
    ["stop_loss", 0.05, "the stop-loss"],
    ["take_profit", 0.2, "the take-profit"],
    ["split_ratio", 0.6, "the earlier/later split"],
    ["permutation_trials", 200, "the number of shuffles"],
    ["rolling_folds", 5, "the number of rolling splits"],
  ])("%s differing blocks it", (field, value, name) => {
    expect(names(A, { ...A, [field]: value })).toEqual([name]);
  });

  it("reads the ticker trimmed and in upper case", () => {
    expect(sameSetup(A, { ...A, ticker: "  reliance.ns " })).toBe(true);
  });

  it("treats a missing, null or empty stop as the same 'off'", () => {
    for (const x of [undefined, null, ""]) {
      expect(sameSetup({ ...A, stop_loss: null, take_profit: undefined }, { ...A, stop_loss: x, take_profit: x })).toBe(true);
    }
  });

  it("treats missing validation settings as the defaults 0.7, 500 and 4", () => {
    expect(sameSetup(A, { ...A, split_ratio: 0.7, permutation_trials: 500, rolling_folds: 4 })).toBe(true);
    expect(sameSetup({ ...A, rolling_folds: 4 }, A)).toBe(true);
  });
});

describe("the settings that count only where they act (AC10)", () => {
  const flat = { ...A, cost_model: "flat" };
  const vol = { ...A, sizing: "vol_target" };
  const built = { ...A, strategy: "macd" };

  it("the flat cost, only under flat costs", () => {
    expect(names(flat, { ...flat, transaction_cost: 0.002 })).toEqual(["the flat cost"]);
    expect(sameSetup(A, { ...A, transaction_cost: 0.002 })).toBe(true);
  });

  it("the slippage, only under market charges", () => {
    expect(names(A, { ...A, slippage_bps: 5 })).toEqual(["the slippage"]);
    expect(sameSetup(flat, { ...flat, slippage_bps: 5 })).toBe(true);
  });

  it("the trade size, only under auto or Indian charges", () => {
    expect(names(A, { ...A, trade_size_inr: 50000 })).toEqual(["the trade size"]);
    expect(names({ ...A, cost_model: "india" }, { ...A, cost_model: "india", trade_size_inr: 50000 })).toEqual(["the trade size"]);
    expect(sameSetup(flat, { ...flat, trade_size_inr: 50000 })).toBe(true);
    expect(sameSetup({ ...A, cost_model: "us" }, { ...A, cost_model: "us", trade_size_inr: 50000 })).toBe(true);
  });

  it("the volatility settings, only under volatility sizing", () => {
    expect(names(vol, { ...vol, target_vol: 0.2 })).toEqual(["the volatility target"]);
    expect(names(vol, { ...vol, vol_window: 60 })).toEqual(["the volatility window"]);
    expect(names(vol, { ...vol, max_leverage: 3 })).toEqual(["the leverage cap"]);
    expect(sameSetup(A, { ...A, target_vol: 0.2, vol_window: 60, max_leverage: 3 })).toBe(true);
  });

  it("long only, only when both cards use a built-in strategy", () => {
    expect(names({ ...built, sides: "long" }, { ...built, sides: "both" })).toEqual(["the sides traded"]);
    // An own rule against a built-in one: its direction is part of the rule.
    expect(sameSetup({ ...A, sides: "long" }, { ...built, sides: "both" })).toBe(true);
    expect(sameSetup({ ...A, sides: "long" }, { ...A, sides: "both" })).toBe(true);
  });

  it("a cost model that differs is named once, never with its leftovers", () => {
    expect(names(flat, { ...A, transaction_cost: 0.005, slippage_bps: 9 })).toEqual(["the cost model"]);
  });
});

describe("the settings that never block (AC11)", () => {
  it.each([
    ["strategy", "momentum"],
    ["rule", { direction: "short", entry: { all: [] }, exit: { all: [] } }],
    ["momentum_lookback", 99],
    ["momentum_threshold", 0.5],
    ["ma_window", 120],
    ["macd_fast", 5],
    ["macd_slow", 40],
    ["macd_signal", 3],
    ["bb_window", 30],
    ["bb_std", 3],
    ["mode", "portfolio"],
    ["tickers", ["TCS.NS"]],
    ["weighting", "inverse_vol"],
    ["weight_window", 30],
    ["max_weight", 0.4],
  ])("%s", (field, value) => {
    expect(sameSetup(A, { ...A, [field]: value })).toBe(true);
  });
});

describe("the message (AC12)", () => {
  it("names one differing setting with both values, in words", () => {
    const text = mismatchText(setupDifferences(A, { ...A, ticker: "TCS.NS" }));
    expect(text).toBe("No comparison: the stock differs (kept RELIANCE.NS, this card TCS.NS). The kept card is still kept.");
  });

  it("names two, with no field names", () => {
    const text = mismatchText(setupDifferences(A, { ...A, start: "2016-01-01", cost_model: "flat", stop_loss: 0.05 }));
    expect(text).toBe(
      "No comparison: the start date differs (kept 2015-01-01, this card 2016-01-01), the cost model differs (kept charges by market, this card a flat cost) and the stop-loss differs (kept off, this card 5%). The kept card is still kept.",
    );
    expect(text).not.toMatch(/cost_model|stop_loss|_/);
  });
});

describe("longOnly (moved here from the workspace)", () => {
  it("follows sides, and never for an own rule", () => {
    expect(longOnly({ ticker: "RELIANCE.NS", strategy: "macd", sides: "auto" })).toBe(true);
    expect(longOnly({ ticker: "TCS.NS", strategy: "rules", sides: "long" })).toBe(false);
  });
});
