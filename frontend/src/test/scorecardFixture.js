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

