import React from "react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import Spinner from "./Spinner";

/**
 * "Your rule's scorecard": the Lesson 5 column of the guided course, filled
 * for the run on screen by one job (POST /jobs/scorecard, brief
 * 2026-12-30-rule-scorecard).
 *
 * Four lines are about this stock (holding, validation, earlier → later,
 * cost). Two are about the rule across the Nifty 50 lists, whether or not this
 * stock is in them, and are labelled so. There is no score, grade or overall
 * pass/fail: the only stamp is the validation badge the Validation tab already
 * gives. The card describes the past; it never calls a rule good.
 */

const TONE_DOT = { gain: "bg-gain", warn: "bg-warn", loss: "bg-loss", faint: "bg-faint" };
const BADGE_TONE = { "Holds up": "gain", Mixed: "warn", "Not proven": "loss", "Nothing to judge": "faint" };

const isNum = (x) => typeof x === "number" && Number.isFinite(x);
export const lakh = (totalReturn) => `₹${(1 + totalReturn).toFixed(2)} lakh`;
export const pct = (x) => (isNum(x) ? `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(1)}%` : "not measured");
const bps = (x) => `${Math.round(x * 10000)} bps`;
const luckCount = (n) => (n < 1 ? "less than one" : `about ${Number(n.toFixed(1))}`);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

function isScanLine(s) {
  return (
    s &&
    ["beats_holding", "tested_against_holding", "ran", "skipped", "unpriced", "expected_by_chance", "survives_correction"].every(
      (k) => isNum(s[k]),
    )
  );
}

/**
 * Whether a finished result has every number the card prints. A result
 * missing one is shown as an error, never as a half-filled card with NaN or
 * "undefined" on it.
 */
export function isCompleteScorecard(r) {
  return Boolean(
    r &&
      typeof r.ticker === "string" &&
      isNum(r.holding?.rule_total_return) &&
      isNum(r.holding?.holding_total_return) &&
      isNum(r.holding?.trades) &&
      isNum(r.verdict?.passed) &&
      isNum(r.verdict?.counted) &&
      typeof r.verdict?.badge === "string" &&
      isScanLine(r.today) &&
      isScanLine(r.members) &&
      r.cost &&
      ["measured", "unprofitable", "no_trades"].includes(r.cost.status) &&
      (r.cost.status !== "measured" || (isNum(r.cost.assumed) && isNum(r.cost.breakeven) && isNum(r.cost.headroom))),
  );
}

/** The scan line's sentence: the count, the luck count, the correction, and any unpriced. */
export function scanLineText(s) {
  const base = `Beat holding on ${s.beats_holding} of ${s.tested_against_holding}; chance alone would give ${luckCount(s.expected_by_chance)}.`;
  const kept =
    s.survives_correction > 0
      ? ` ${s.survives_correction} still ${s.survives_correction === 1 ? "stands" : "stand"} after correcting for testing ${s.tested_against_holding} at once.`
      : ` None stands after correcting for testing ${s.tested_against_holding} at once.`;
  const gone = s.unpriced > 0 ? ` ${plural(s.unpriced, "stock", "stocks")} could not be priced.` : "";
  return base + kept + gone;
}

export function costText(c) {
  if (c.status === "unprofitable") {
    return "The rule loses money before any cost is charged, so there is no headroom to measure.";
  }
  if (c.status === "no_trades") {
    return "The rule never trades in this period, so there is no cost to test.";
  }
  return `Assumes ${bps(c.assumed)} a side and breaks even at ${bps(c.breakeven)}: ${c.headroom.toFixed(1)}× headroom.`;
}

function Line({ label, children, action, testId }) {
  return (
    <li className="grid sm:grid-cols-[minmax(0,13rem)_minmax(0,1fr)] gap-x-6 gap-y-1 py-3 border-t border-border first:border-t-0" data-testid={testId}>
      <p className="text-sm font-medium text-foreground">{label}</p>
      <div className="min-w-0 text-sm text-graphite leading-relaxed break-words">
        {children}
        {action && <div className="mt-1">{action}</div>}
      </div>
    </li>
  );
}

function Group({ title, note, children, testId }) {
  return (
    <section className="mt-5" data-testid={testId}>
      <p className="eyebrow">{title}</p>
      {note && <p className="text-xs text-graphite mt-1 max-w-prose leading-relaxed">{note}</p>}
      <ul className="mt-2">{children}</ul>
    </section>
  );
}

const linkCls = "text-pencil hover:underline text-xs";

/**
 * `state` is { status: "queued" | "running" | "done" | "error", result?, error? }.
 * `onOpenResults` shows the Results tab; `scanTo` is a router location for the
 * Scan page on this set-up (it does not run anything until pressed there).
 */
export default function RuleScorecard({ state, onRetry, onOpenResults, scanTo, className }) {
  if (!state) return null;
  const shell = cn("sheet p-5 sm:p-6 min-w-0", className);

  // "starting" (sent, no answer yet), "queued" or "running". A "done" with no
  // result yet (the job's status heard before its result) is still waiting:
  // the card never renders a finished state it cannot fill.
  const finished = state.status === "done" && state.result;
  if (!finished && state.status !== "error") {
    return (
      <section className={shell} aria-busy="true" data-testid="rule-scorecard">
        <p className="eyebrow mb-2">Scorecard for this rule</p>
        <div className="flex items-center gap-3 text-graphite">
          <Spinner className="text-pencil" />
          {state.status === "queued" ? (
            <p className="text-sm" role="status">
              Waiting in line… other validations and scans are running; this starts as soon as there is room.
            </p>
          ) : (
            <p className="text-sm" role="status">
              Working: the backtest, the validation and both Nifty 50 scans. This can take up to a minute.
            </p>
          )}
        </div>
      </section>
    );
  }

  if (state.status === "error") {
    const limit = state.error?.status === 402;
    return (
      <section className={shell} role="alert" data-testid="rule-scorecard">
        <p className="eyebrow mb-2">Scorecard for this rule</p>
        <p className="text-sm text-foreground leading-relaxed break-words">{state.error?.message || "The scorecard could not be made."}</p>
        {/* Only when the server answered: after the 10-minute give-up the job
            may still finish, and then it is charged (as for validation). */}
        {state.error?.status && (
          <p className="text-xs text-graphite mt-1">Nothing is taken from your allowance for a scorecard that did not finish.</p>
        )}
        <div className="mt-3">
          {limit ? (
            <Button asChild variant="outline" size="sm">
              <Link to="/limits">See the limits</Link>
            </Button>
          ) : (
            <Button variant="outline" size="sm" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      </section>
    );
  }

  const r = state.result;
  const v = r.verdict;
  const checks = Object.entries(v.checks || {});
  const skipped = r.today.skipped + r.members.skipped;
  const unpriced = r.today.unpriced + r.members.unpriced;

  return (
    <section className={shell} aria-labelledby="scorecard-heading" data-testid="rule-scorecard">
      <p className="eyebrow mb-2">Scorecard for this rule</p>
      <h3 id="scorecard-heading" className="font-display text-xl font-semibold text-foreground break-words">
        {r.ticker} · {r.start} → {r.end}
      </h3>
      <p className="text-xs text-graphite mt-1.5 max-w-prose leading-relaxed" data-testid="scorecard-past">
        This card describes what the rule did on past prices. It is not a forecast and not advice, and it
        does not rate the rule.
      </p>

      <Group title={`About ${r.ticker}`} testId="scorecard-stock">
        <Line
          label="Rule against holding"
          testId="scorecard-holding"
          action={
            <button type="button" className={linkCls} onClick={onOpenResults}>
              See it on the Results tab
            </button>
          }
        >
          ₹1 lakh became <strong className="text-foreground font-medium">{lakh(r.holding.rule_total_return)}</strong> with
          the rule over {plural(r.holding.trades, "trade", "trades")}; holding the stock, it became{" "}
          <strong className="text-foreground font-medium">{lakh(r.holding.holding_total_return)}</strong>.
        </Line>
        <Line label="Validation checks" testId="scorecard-validation">
          <span className="inline-flex flex-wrap items-center gap-2">
            <span>
              {v.passed} of {v.counted} checks passed
            </span>
            <Badge size="sm" variant={BADGE_TONE[v.badge] || "faint"}>
              {v.badge}
            </Badge>
          </span>
          {checks.length > 0 && (
            <ul className="flex flex-wrap gap-x-3 gap-y-1 mt-1.5" aria-label="Checks">
              {checks.map(([name, tone]) => (
                <li key={name} className="inline-flex items-center gap-1.5 text-xs">
                  <span className={cn("h-1.5 w-1.5 rounded-full", TONE_DOT[tone] || TONE_DOT.faint)} aria-hidden="true" />
                  {name}
                </li>
              ))}
            </ul>
          )}
        </Line>
        <Line label="Earlier part → later part" testId="scorecard-split">
          {pct(v.earlier)} → {pct(v.later)}
        </Line>
        <Line
          label="Cost headroom"
          testId="scorecard-cost"
          action={
            <button type="button" className={linkCls} onClick={onOpenResults}>
              See Cost tolerance on the Results tab
            </button>
          }
        >
          {costText(r.cost)}
        </Line>
      </Group>

      <Group
        title="The rule across the Nifty 50"
        testId="scorecard-scans"
        note={`These two lines run the same rule on every Nifty 50 stock. They describe the rule across the list, not ${r.ticker}, and they are the same whether or not ${r.ticker} is in it.`}
      >
        <Line label="Today's Nifty 50" testId="scorecard-today">
          {scanLineText(r.today)}
        </Line>
        <Line label="Members at the time" testId="scorecard-members">
          {scanLineText(r.members)}
        </Line>
      </Group>

      <div className="mt-4 border-t border-border pt-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
        <p className="text-xs text-graphite max-w-prose leading-relaxed" data-testid="scorecard-stored">
          The scans use Finertia&rsquo;s stored nightly prices.{" "}
          {skipped > 0
            ? `${plural(skipped, "row was", "rows were")} skipped${unpriced > 0 ? `, ${unpriced} of them because no stored prices exist` : ""}.`
            : "No stock was skipped."}
        </p>
        {scanTo && (
          <Link to={scanTo.pathname} state={scanTo.state} className={linkCls}>
            Open Scan with this set-up
          </Link>
        )}
      </div>
    </section>
  );
}
