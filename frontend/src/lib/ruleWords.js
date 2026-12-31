/**
 * A rule in words, for the heading of each column when two scorecards sit
 * side by side (brief 2026-12-31-compare-two-rules, AC16 and AC17).
 *
 * An own rule (strategy "rules") is read from its JSON with the indicator and
 * comparison names the rule builder shows, so the heading reads the way the
 * user built it: "Enter when Price is above SMA (200 days); exit when Price is
 * below SMA (200 days)." A built-in strategy is named with its own numbers.
 * Two different rules always get two different headings, never "Your rule".
 */
import { INDICATORS, OPS, DEFAULT_RULE } from "../components/RuleBuilder";

const OP_WORDS = Object.fromEntries(OPS.map((o) => [o.id, o.label]));

// The builder's own parameter names (RuleBuilder PARAM_LABEL), with "days"
// after the number: "SMA (200 days)", "Bollinger upper (20 days, width 2)".
const num = (x) => (typeof x === "number" && Number.isFinite(x) ? String(Number(x.toFixed(6))) : String(x));

function paramWords(ind, operand) {
  const spec = INDICATORS[ind]?.params || {};
  return Object.keys(spec).map((p) => {
    const v = num(operand[p] ?? spec[p]);
    return p === "n" ? `${v} days` : p === "k" ? `width ${v}` : `${p} ${v}`;
  });
}

export function operandWords(operand) {
  if (!operand || typeof operand !== "object") return "?";
  if ("value" in operand) return num(operand.value);
  const label = INDICATORS[operand.ind]?.label || String(operand.ind);
  const params = paramWords(operand.ind, operand);
  return params.length ? `${label} (${params.join(", ")})` : label;
}

export function conditionWords(c) {
  return `${operandWords(c.left)} ${OP_WORDS[c.op] || c.op} ${operandWords(c.right)}`;
}

/** "A and B" for an `all` block, "A or B" for an `any` block. */
export function blockWords(block) {
  if (!block) return "?";
  const joiner = Array.isArray(block.any) ? " or " : " and ";
  const conds = block.all || block.any || [];
  return conds.map(conditionWords).join(joiner);
}

/** An own rule's JSON in words. A short rule says so first. */
export function ownRuleWords(rule) {
  const r = rule || DEFAULT_RULE;
  const body = `when ${blockWords(r.entry)}; exit when ${blockWords(r.exit)}.`;
  return r.direction === "short" ? `Short position: enter ${body}` : `Enter ${body}`;
}

const BUILT_IN = {
  momentum: (p) =>
    `Momentum: lookback ${num(p.momentum_lookback ?? 20)} days, moving average ${num(p.ma_window ?? 50)} days, threshold ${num(p.momentum_threshold ?? 0.02)}.`,
  macd: (p) => `MACD: fast ${num(p.macd_fast ?? 12)}, slow ${num(p.macd_slow ?? 26)}, signal ${num(p.macd_signal ?? 9)}.`,
  bollinger: (p) => `Bollinger: window ${num(p.bb_window ?? 20)} days, width ${num(p.bb_std ?? 2)}.`,
};

/** The rule a scorecard's request (`cfg`) ran, in words. */
export function ruleInWords(cfg) {
  if (!cfg) return "?";
  if (cfg.strategy === "rules") return ownRuleWords(cfg.rule);
  const built = BUILT_IN[cfg.strategy];
  return built ? built(cfg) : `${cfg.strategy}.`;
}
