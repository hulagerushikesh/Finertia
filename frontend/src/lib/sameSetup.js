/**
 * Whether two scorecards were made on the same set-up, so that putting them
 * side by side compares the rules and nothing else (brief
 * 2026-12-31-compare-two-rules, AC9–AC12).
 *
 * It reads the request each card was made with (its `cfg`), never the live
 * panel and never the result. A setting counts only where it acts: the flat
 * cost only under flat costs, slippage only under market charges, and so on.
 * The rule itself, and its strategy's numbers, never block: they are what is
 * being compared.
 */

/** Whether a single-stock run held its short signals as cash (backend
 * schemas.BacktestRequest.long_only_for). Links from before the setting meant
 * both sides, so a missing value is "both". */
export function longOnly(p) {
  if (!p || p.strategy === "rules") return false;
  const sides = p.sides || "both";
  if (sides === "auto") return /\.(NS|BO)$/i.test(p.ticker || "");
  return sides === "long";
}

const VALIDATION_DEFAULTS = { split_ratio: 0.7, permutation_trials: 500, rolling_folds: 4 };

const isOff = (x) => x === undefined || x === null || x === "";
const numOrOff = (x) => (isOff(x) ? null : Number(x));
const pctText = (x) => `${Number((x * 100).toFixed(2))}%`;
const bpsText = (x) => `${Number(x.toFixed(2))} bps`;

const COST_MODEL = { flat: "a flat cost", auto: "charges by market", us: "United States charges", india: "Indian charges" };
const SIZING = { fixed: "fixed size", vol_target: "volatility target" };

const costModel = (c) => c.cost_model || "flat";
const sizing = (c) => c.sizing || "fixed";

/**
 * Each setting: how to read it from a cfg (`get`, values compared with ===),
 * how to say a value (`say`), its name in words, and when it acts (`when`,
 * checked on both cards).
 */
const SETTINGS = [
  { name: "the stock", get: (c) => String(c.ticker || "").trim().toUpperCase(), say: (v) => v || "none" },
  { name: "the start date", get: (c) => String(c.start || "").trim(), say: (v) => v || "none" },
  { name: "the end date", get: (c) => String(c.end || "").trim(), say: (v) => v || "none" },
  { name: "the cost model", get: costModel, say: (v) => COST_MODEL[v] || v },
  {
    name: "the flat cost",
    get: (c) => numOrOff(c.transaction_cost),
    say: (v) => (v === null ? "none" : bpsText(v * 10000)),
    when: (c) => costModel(c) === "flat",
  },
  {
    name: "the slippage",
    get: (c) => numOrOff(c.slippage_bps ?? 2),
    say: (v) => (v === null ? "none" : bpsText(v)),
    when: (c) => costModel(c) !== "flat",
  },
  {
    name: "the trade size",
    get: (c) => numOrOff(c.trade_size_inr),
    say: (v) => (v === null ? "not set" : `₹${v.toLocaleString("en-IN")}`),
    when: (c) => ["auto", "india"].includes(costModel(c)),
  },
  { name: "the position sizing", get: sizing, say: (v) => SIZING[v] || v },
  {
    name: "the volatility target",
    get: (c) => numOrOff(c.target_vol),
    say: (v) => (v === null ? "not set" : pctText(v)),
    when: (c) => sizing(c) === "vol_target",
  },
  {
    name: "the volatility window",
    get: (c) => numOrOff(c.vol_window),
    say: (v) => (v === null ? "not set" : `${v} days`),
    when: (c) => sizing(c) === "vol_target",
  },
  {
    name: "the leverage cap",
    get: (c) => numOrOff(c.max_leverage),
    say: (v) => (v === null ? "not set" : `${v}×`),
    when: (c) => sizing(c) === "vol_target",
  },
  { name: "the stop-loss", get: (c) => numOrOff(c.stop_loss), say: (v) => (v === null ? "off" : pctText(v)) },
  { name: "the take-profit", get: (c) => numOrOff(c.take_profit), say: (v) => (v === null ? "off" : pctText(v)) },
  {
    name: "the earlier/later split",
    get: (c) => numOrOff(c.split_ratio ?? VALIDATION_DEFAULTS.split_ratio),
    say: (v) => `${pctText(v)} earlier`,
  },
  {
    name: "the number of shuffles",
    get: (c) => numOrOff(c.permutation_trials ?? VALIDATION_DEFAULTS.permutation_trials),
    say: (v) => String(v),
  },
  {
    name: "the number of rolling splits",
    get: (c) => numOrOff(c.rolling_folds ?? VALIDATION_DEFAULTS.rolling_folds),
    say: (v) => String(v),
  },
  {
    name: "the sides traded",
    get: (c) => longOnly(c),
    say: (v) => (v ? "long only" : "long and short"),
    // Own rules carry their direction in the rule, which is compared as the rule.
    when: (c) => c.strategy !== "rules",
  },
];

/**
 * The settings that differ between the kept card's request and this card's,
 * as [{ name, kept, current }] in words. Empty when they match.
 */
export function setupDifferences(kept, current) {
  const a = kept || {};
  const b = current || {};
  const out = [];
  for (const s of SETTINGS) {
    if (s.when && !(s.when(a) && s.when(b))) continue;
    const va = s.get(a);
    const vb = s.get(b);
    if (va !== vb) out.push({ name: s.name, kept: s.say(va), current: s.say(vb) });
  }
  return out;
}

export const sameSetup = (kept, current) => setupDifferences(kept, current).length === 0;

/**
 * "No comparison: the stock differs (kept RELIANCE.NS, this card TCS.NS). The
 * kept card is still kept."
 */
export function mismatchText(diffs) {
  const parts = diffs.map((d) => `${d.name} differs (kept ${d.kept}, this card ${d.current})`);
  const joined = parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}` : parts[0];
  return `No comparison: ${joined}. The kept card is still kept.`;
}
