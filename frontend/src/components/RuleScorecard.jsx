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

/*
 * Each line's value, for one result. The single card and the comparison both
 * print these, so the two always read the same and no column is styled apart
 * from the other: the only colour that depends on a figure is the validation
 * badge and its check dots (marked data-tone).
 */
function HoldingValue({ r }) {
  return (
    <>
      ₹1 lakh became <strong className="text-foreground font-medium">{lakh(r.holding.rule_total_return)}</strong> with
      the rule over {plural(r.holding.trades, "trade", "trades")}; holding the stock, it became{" "}
      <strong className="text-foreground font-medium">{lakh(r.holding.holding_total_return)}</strong>.
    </>
  );
}

function ValidationValue({ r }) {
  const v = r.verdict;
  const checks = Object.entries(v.checks || {});
  return (
    <>
      <span className="inline-flex flex-wrap items-center gap-2">
        <span>
          {v.passed} of {v.counted} checks passed
        </span>
        <Badge size="sm" variant={BADGE_TONE[v.badge] || "faint"} data-tone="badge">
          {v.badge}
        </Badge>
      </span>
      {checks.length > 0 && (
        <ul className="flex flex-wrap gap-x-3 gap-y-1 mt-1.5" aria-label="Checks">
          {checks.map(([name, tone]) => (
            <li key={name} className="inline-flex items-center gap-1.5 text-xs">
              <span
                className={cn("h-1.5 w-1.5 rounded-full", TONE_DOT[tone] || TONE_DOT.faint)}
                aria-hidden="true"
                data-tone="dot"
              />
              {name}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

const splitText = (r) => `${pct(r.verdict.earlier)} → ${pct(r.verdict.later)}`;

/** Rows skipped by the two scans, and how many of them had no stored prices. */
export function storedText(r) {
  const skipped = r.today.skipped + r.members.skipped;
  const unpriced = r.today.unpriced + r.members.unpriced;
  return skipped > 0
    ? `${plural(skipped, "row was", "rows were")} skipped${unpriced > 0 ? `, ${unpriced} of them because no stored prices exist` : ""}.`
    : "No stock was skipped.";
}

const keepNoteCls = "text-xs text-graphite leading-relaxed max-w-prose";

/**
 * `state` is { status: "queued" | "running" | "done" | "error", result?, error? }.
 * `onOpenResults` shows the Results tab; `scanTo` is a router location for the
 * Scan page on this set-up (it does not run anything until pressed there).
 * A finished card offers "Keep to compare" when `onKeep` is given; `kept`
 * marks it as the kept card, with `onRemoveKept` (brief
 * 2026-12-31-compare-two-rules).
 */
export default function RuleScorecard({ state, onRetry, onOpenResults, scanTo, onKeep, kept = false, onRemoveKept, className }) {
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
          <HoldingValue r={r} />
        </Line>
        <Line label="Validation checks" testId="scorecard-validation">
          <ValidationValue r={r} />
        </Line>
        <Line label="Earlier part → later part" testId="scorecard-split">
          {splitText(r)}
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
          The scans use Finertia&rsquo;s stored nightly prices. {storedText(r)}
        </p>
        {scanTo && (
          <Link to={scanTo.pathname} state={scanTo.state} className={linkCls}>
            Open Scan with this set-up
          </Link>
        )}
      </div>

      {kept ? (
        <div className="mt-4 border-t border-border pt-3 flex flex-wrap items-center gap-x-4 gap-y-2" data-testid="scorecard-kept">
          <Badge size="sm" variant="outline">
            Kept to compare
          </Badge>
          <p className={cn(keepNoteCls, "flex-1 min-w-[12rem]")}>
            Now change the rule, run the backtest on the same stock and dates, and press Scorecard for this
            rule: the two cards then show side by side. The kept card is lost on a reload.
          </p>
          <Button variant="outline" size="sm" onClick={onRemoveKept}>
            Remove kept card
          </Button>
        </div>
      ) : (
        onKeep && (
          <div className="mt-4 border-t border-border pt-3 flex flex-wrap items-center gap-x-4 gap-y-2" data-testid="scorecard-keep">
            <Button variant="outline" size="sm" onClick={onKeep}>
              Keep to compare
            </Button>
            <p className={cn(keepNoteCls, "flex-1 min-w-[12rem]")}>
              Holds this card while you try another rule on the same stock and dates. Keeping it sends
              nothing and uses nothing; it is lost on a reload.
            </p>
          </div>
        )
      )}
    </section>
  );
}

const SIDES = [
  { key: "a", tag: "Kept rule" },
  { key: "b", tag: "This run's rule" },
];

// Label, then the two values: three columns from md up; below that the label
// with each value under it, tagged with its rule. Both value cells share one
// class list, whatever they hold (AC20).
const ROW = "grid md:grid-cols-[minmax(0,11rem)_minmax(0,1fr)_minmax(0,1fr)] gap-x-6 gap-y-2";
const VALUE = "min-w-0 text-sm text-graphite leading-relaxed break-words";
const TAG = "block md:sr-only text-2xs font-mono uppercase tracking-wider text-faint mb-0.5";

function CompareLine({ label, testId, render }) {
  return (
    <li className={cn(ROW, "py-3 border-t border-border first:border-t-0")} data-testid={testId}>
      <p className="text-sm font-medium text-foreground">{label}</p>
      {SIDES.map((s) => (
        <div key={s.key} className={VALUE} data-testid={`${testId}-${s.key}`}>
          <span className={TAG}>{s.tag}</span>
          {render(s.key)}
        </div>
      ))}
    </li>
  );
}

/**
 * Two scorecards on the same set-up, side by side: the kept one (rule A) and
 * the run on screen (rule B). `kept` and `current` are { result, cfg }, and
 * `words` gives each rule in words. Same lines, same order and the same
 * labels as one card; no difference is computed, nothing is highlighted, and
 * neither column is named ahead of the other. It sends nothing: both cards
 * are already paid for.
 */
export function RuleComparison({ kept, current, words, onRemoveKept, className }) {
  const pick = { a: kept.result, b: current.result };
  const ticker = current.result.ticker;
  return (
    <section
      className={cn("sheet p-5 sm:p-6 min-w-0", className)}
      aria-labelledby="comparison-heading"
      data-testid="rule-comparison"
    >
      <p className="eyebrow mb-2">Two scorecards side by side</p>
      <h3 id="comparison-heading" className="font-display text-xl font-semibold text-foreground break-words">
        {ticker} · {current.result.start} → {current.result.end}
      </h3>
      <p className="text-xs text-graphite mt-1.5 max-w-prose leading-relaxed" data-testid="comparison-past">
        These cards describe what each rule did on past prices. This is not a forecast and not advice, and it does
        not rate either rule.
      </p>

      <div className={cn(ROW, "mt-5 border-t border-border pt-3")} data-testid="comparison-heads">
        <p className="hidden md:block eyebrow">The rules</p>
        {SIDES.map((s) => (
          <div key={s.key} className="min-w-0" data-testid={`comparison-head-${s.key}`}>
            <p className="eyebrow">{s.tag}</p>
            <p className="text-sm font-medium text-foreground leading-snug break-words mt-1">{words[s.key]}</p>
          </div>
        ))}
      </div>

      <Group title={`About ${ticker}`} testId="comparison-stock">
        <CompareLine label="Rule against holding" testId="comparison-holding" render={(k) => <HoldingValue r={pick[k]} />} />
        <CompareLine label="Validation checks" testId="comparison-validation" render={(k) => <ValidationValue r={pick[k]} />} />
        <CompareLine label="Earlier part → later part" testId="comparison-split" render={(k) => splitText(pick[k])} />
        <CompareLine label="Cost headroom" testId="comparison-cost" render={(k) => costText(pick[k].cost)} />
      </Group>

      <Group
        title="The rule across the Nifty 50"
        testId="comparison-scans"
        note={`These two lines run each rule on every Nifty 50 stock. They describe each rule across the list, not ${ticker}, and they are the same whether or not ${ticker} is in it.`}
      >
        <CompareLine label="Today's Nifty 50" testId="comparison-today" render={(k) => scanLineText(pick[k].today)} />
        <CompareLine label="Members at the time" testId="comparison-members" render={(k) => scanLineText(pick[k].members)} />
      </Group>

      <div className={cn(ROW, "mt-4 border-t border-border pt-3")} data-testid="comparison-stored">
        <p className="text-xs text-graphite leading-relaxed">The scans use Finertia&rsquo;s stored nightly prices.</p>
        {SIDES.map((s) => (
          <p key={s.key} className="min-w-0 text-xs text-graphite leading-relaxed break-words" data-testid={`comparison-stored-${s.key}`}>
            <span className={TAG}>{s.tag}</span>
            {storedText(pick[s.key])}
          </p>
        ))}
      </div>

      <div className="mt-4 border-t border-border pt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <p className={cn(keepNoteCls, "flex-1 min-w-[12rem]")}>
          The kept card is shown again as it was made; nothing was run again for it. It is lost on a reload.
        </p>
        <Button variant="outline" size="sm" onClick={onRemoveKept}>
          Remove kept card
        </Button>
      </div>
    </section>
  );
}

/**
 * The one line that says a card is kept, on any result where neither the
 * comparison nor the mismatch message shows it (AC4).
 */
export function KeptCardLine({ kept, words, onRemoveKept }) {
  return (
    <div
      className="sheet px-4 py-3 flex flex-wrap items-center gap-x-4 gap-y-2 min-w-0"
      data-testid="kept-card-line"
    >
      <p className="flex-1 min-w-[12rem] text-sm text-graphite leading-relaxed break-words">
        <span className="font-medium text-foreground">Kept to compare: </span>
        {kept.result.ticker}, {kept.result.start} → {kept.result.end}. {words}
      </p>
      <Button variant="outline" size="sm" onClick={onRemoveKept}>
        Remove kept card
      </Button>
    </div>
  );
}

/** The set-ups differ: say how, in words, and keep the kept card (AC12). */
export function KeptMismatch({ text, onRemoveKept }) {
  return (
    <div
      className="sheet border-l-2 border-l-warn px-4 py-3 flex flex-wrap items-center gap-x-4 gap-y-2 min-w-0"
      role="status"
      data-testid="kept-mismatch"
    >
      <p className="flex-1 min-w-[12rem] text-sm text-foreground leading-relaxed break-words">{text}</p>
      <Button variant="outline" size="sm" onClick={onRemoveKept}>
        Remove kept card
      </Button>
    </div>
  );
}
