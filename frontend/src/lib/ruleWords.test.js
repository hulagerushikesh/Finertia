/** A rule in words (brief 2026-12-31-compare-two-rules, AC16 and AC17). */
import { describe, expect, it } from "vitest";
import { ruleInWords, ownRuleWords, operandWords } from "./ruleWords";
import FIG from "./courseFigures.json";
import { DEFAULTS } from "../components/ConfigPanel";

const own = (rule) => ({ strategy: "rules", rule });
const cond = (left, op, right) => ({ left, op, right });

describe("the course's two rules (AC16)", () => {
  it("reads the 200-day rule with the rule builder's names", () => {
    expect(ruleInWords(own(FIG.rules.sma200.rule))).toBe(
      "Enter when Price is above SMA (200 days); exit when Price is below SMA (200 days).",
    );
  });

  it("reads the 2-day RSI rule with the rule builder's names", () => {
    expect(ruleInWords(own(FIG.rules.rsi_fast.rule))).toBe(
      "Enter when RSI (2 days) is below 10; exit when RSI (2 days) is above 70.",
    );
  });
});

describe("other rules (AC17)", () => {
  it("joins several conditions with 'and' for all and 'or' for any", () => {
    const rule = {
      direction: "long",
      entry: {
        all: [
          cond({ ind: "close" }, ">", { ind: "sma", n: 200 }),
          cond({ ind: "rsi", n: 14 }, "<", { value: 30 }),
        ],
      },
      exit: {
        any: [
          cond({ ind: "rsi", n: 14 }, ">", { value: 70 }),
          cond({ ind: "close" }, "crosses_below", { ind: "ema", n: 50 }),
        ],
      },
    };
    expect(ownRuleWords(rule)).toBe(
      "Enter when Price is above SMA (200 days) and RSI (14 days) is below 30; exit when RSI (14 days) is above 70 or Price crosses below EMA (50 days).",
    );
  });

  it("says a short rule is short, in the heading", () => {
    const rule = { ...FIG.rules.sma200.rule, direction: "short" };
    expect(ownRuleWords(rule)).toMatch(/^Short position: enter when Price is above SMA \(200 days\)/);
  });

  it("names indicators with several parameters", () => {
    expect(operandWords({ ind: "macd_signal", fast: 12, slow: 26, signal: 9 })).toBe("MACD signal (fast 12, slow 26, signal 9)");
    expect(operandWords({ ind: "bb_upper", n: 20, k: 2.5 })).toBe("Bollinger upper (20 days, width 2.5)");
    expect(operandWords({ ind: "highest", n: 50 })).toBe("Highest close (50 days)");
    expect(operandWords({ value: 0.5 })).toBe("0.5");
  });

  it("names a built-in strategy and its own numbers", () => {
    expect(ruleInWords({ ...DEFAULTS, strategy: "momentum" })).toBe(
      "Momentum: lookback 20 days, moving average 50 days, threshold 0.02.",
    );
    expect(ruleInWords({ ...DEFAULTS, strategy: "macd", macd_fast: 8 })).toBe("MACD: fast 8, slow 26, signal 9.");
    expect(ruleInWords({ ...DEFAULTS, strategy: "bollinger" })).toBe("Bollinger: window 20 days, width 2.");
  });

  it("never gives two different rules the same or a generic heading", () => {
    const cfgs = [
      own(FIG.rules.sma200.rule),
      own(FIG.rules.rsi_fast.rule),
      own(FIG.rules.rsi_dip.rule),
      own(FIG.rules.breakout.rule),
      { ...DEFAULTS, strategy: "momentum" },
      { ...DEFAULTS, strategy: "momentum", ma_window: 100 },
      { ...DEFAULTS, strategy: "macd" },
      { ...DEFAULTS, strategy: "bollinger" },
    ];
    const words = cfgs.map(ruleInWords);
    expect(new Set(words).size).toBe(cfgs.length);
    for (const w of words) expect(w).not.toMatch(/your rule|own rule/i);
  });
});
