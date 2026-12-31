/**
 * A finished scorecard job result, shaped as the API contract states
 * (planning/briefs/2026-12-30-rule-scorecard.md), filled with the 200-day
 * rule's figures from courseFigures.json. Tests only.
 */
import FIG from "../lib/courseFigures.json";

const S = FIG.rules.sma200;
const line = (s, extra) => ({
  universe: extra.universe,
  universe_title: extra.title,
  universe_as_of: "2026-12-01",
  beats_holding: s.beats_holding,
  tested_against_holding: s.tested_against_holding,
  ran: s.ran,
  skipped: s.skipped,
  unpriced: extra.unpriced ?? 0,
  expected_by_chance: s.expected_by_chance,
  survives_correction: s.survives_correction,
});

/** The Lesson 5 column for the 200-day rule, as the job returns it. */
export const REFERENCE = {
  ticker: FIG.ticker,
  start: FIG.start,
  end: FIG.end,
  strategy: "rules",
  rule: S.rule,
  holding: { rule_total_return: S.total_return, holding_total_return: FIG.holding_total_return, trades: S.trades },
  verdict: {
    passed: S.validation.passed,
    counted: S.validation.counted,
    badge: S.validation.badge,
    checks: S.validation.checks,
    earlier: S.validation.earlier,
    later: S.validation.later,
  },
  today: line(S.today, { universe: "nifty50", title: "Nifty 50" }),
  members: line(S.members, { universe: "nifty50_history", title: "Nifty 50, members at the time" }),
  cost: S.cost,
  duration_ms: 41000,
};


/** The set-up the course links open (courseLink in pages/learn/course.jsx),
 * as the workspace holds it after a run: the `cfg` a scorecard is made with. */
export const COURSE_CFG = {
  ticker: FIG.ticker,
  start: FIG.start,
  end: FIG.end,
  strategy: "rules",
  cost_model: FIG.cost_model,
  slippage_bps: FIG.slippage_bps,
  sizing: "fixed",
  transaction_cost: 0.001,
  trade_size_inr: null,
  stop_loss: null,
  take_profit: null,
  target_vol: 0.15,
  vol_window: 20,
  max_leverage: 2,
  sides: "both",
  mode: "single",
  rule: S.rule,
};

const F = FIG.rules.rsi_fast;

/**
 * The 2-day RSI rule's card (rule B of the course comparison). Sourced from
 * courseFigures.json: total return, trades, cost and holding. NOT sourced:
 * build_course_figures.py runs rsi_fast with no validation and no scans, so
 * the verdict, the earlier/later split and both scan lines below are MADE UP
 * for tests only and must never be quoted as figures (brief
 * 2026-12-31-compare-two-rules, conflict 1).
 */
export const RSI_FAST = {
  ...REFERENCE,
  rule: F.rule,
  holding: { rule_total_return: F.total_return, holding_total_return: FIG.holding_total_return, trades: F.trades },
  // Made up.
  verdict: {
    passed: 2,
    counted: 5,
    badge: "Mixed",
    checks: { "Above zero": "loss", "Against holding": "loss", "Every split": "gain", "Timing vs luck": "warn", "Unseen data": "gain" },
    earlier: -0.031,
    later: 0.012,
  },
  // Made up.
  today: { ...REFERENCE.today, beats_holding: 3, survives_correction: 1, skipped: 2, unpriced: 1 },
  // Made up.
  members: { ...REFERENCE.members, beats_holding: 4, ran: 76, tested_against_holding: 71, skipped: 6, unpriced: 0 },
  cost: F.cost,
  duration_ms: 39000,
};

export const RSI_FAST_CFG = { ...COURSE_CFG, rule: F.rule };
