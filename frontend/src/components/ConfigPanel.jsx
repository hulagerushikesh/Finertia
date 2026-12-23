import React, { useState, useRef, useEffect } from "react";
import { ChevronRight, X, RotateCcw } from "lucide-react";
import { AnimatePresence, m, useReducedMotion } from "motion/react";
import Tooltip from "./Tooltip";
import Spinner from "./Spinner";
import RuleBuilder, { DEFAULT_RULE } from "./RuleBuilder";
import CostModelField from "./CostModelField";
import costTable from "../lib/costModels.json";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import { Badge } from "@/components/ui/badge";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import { PRESETS, presetRange, matchingPreset, describeRange } from "../utils/dates";
import { feature } from "../lib/features";
import indianTickers from "../lib/indianTickers.json";

// A curated list rather than a symbol-search API: it needs no key, no network
// call, and no rate limit, and these cover the overwhelming majority of what
// anyone types into a backtester. The field stays free-text, so any ticker
// yfinance accepts still works — this is a shortcut, not a whitelist.
const COMMON_TICKERS = [
  { symbol: "AAPL", name: "Apple" },
  { symbol: "MSFT", name: "Microsoft" },
  { symbol: "GOOGL", name: "Alphabet" },
  { symbol: "AMZN", name: "Amazon" },
  { symbol: "NVDA", name: "NVIDIA" },
  { symbol: "META", name: "Meta Platforms" },
  { symbol: "TSLA", name: "Tesla" },
  { symbol: "JPM", name: "JPMorgan Chase" },
  { symbol: "V", name: "Visa" },
  { symbol: "WMT", name: "Walmart" },
  { symbol: "XOM", name: "Exxon Mobil" },
  { symbol: "JNJ", name: "Johnson & Johnson" },
  { symbol: "KO", name: "Coca-Cola" },
  { symbol: "DIS", name: "Walt Disney" },
  { symbol: "NFLX", name: "Netflix" },
  { symbol: "AMD", name: "AMD" },
  { symbol: "INTC", name: "Intel" },
  { symbol: "BA", name: "Boeing" },
  { symbol: "SPY", name: "S&P 500 ETF" },
  { symbol: "QQQ", name: "Nasdaq 100 ETF" },
  { symbol: "IWM", name: "Russell 2000 ETF" },
  { symbol: "DIA", name: "Dow Jones ETF" },
  { symbol: "GLD", name: "Gold ETF" },
  { symbol: "TLT", name: "20+ Year Treasury ETF" },
  { symbol: "BTC-USD", name: "Bitcoin" },
  { symbol: "ETH-USD", name: "Ethereum" },
  { symbol: "^GSPC", name: "S&P 500 Index" },
  { symbol: "^IXIC", name: "Nasdaq Composite" },
  // The Nifty 50 and Nifty Next 50 (the index scan's lists), after the US
  // names so a short query that fits both ("BA", "M") offers the US one first.
  ...indianTickers.tickers,
];

/**
 * Rank matches so the most likely intent is highlighted first.
 *
 * A plain substring test is not enough: "ETF" is literally inside "N-ETF-LIX",
 * so Netflix would outrank every actual ETF and Enter would pick the wrong one.
 * Symbol matches beat name matches, and a match at a word start beats one
 * buried mid-word.
 */
function score(t, q) {
  const name = t.name.toUpperCase();
  if (t.symbol === q) return 0;
  if (t.symbol.startsWith(q)) return 1;
  if (t.symbol.includes(q)) return 2;
  // \b would not fire before "&" or a digit, so word starts are checked directly.
  if (name.split(/[\s&-]+/).some((w) => w.startsWith(q))) return 3;
  if (name.includes(q)) return 4;
  return Infinity;
}

function matchTickers(query) {
  const q = query.trim().toUpperCase();
  if (!q) return COMMON_TICKERS.slice(0, 8);
  return COMMON_TICKERS.map((t) => ({ t, s: score(t, q) }))
    .filter((x) => x.s !== Infinity)
    .sort((a, b) => a.s - b.s)
    .slice(0, 8)
    .map((x) => x.t);
}

/**
 * Free-text ticker input with suggestions. Keyboard-navigable, no <form>.
 *
 * `onCommit` is optional: single-ticker mode just writes the chosen symbol back
 * through onChange, while the portfolio chip list needs picking a suggestion to
 * mean "add this holding" rather than "replace the field".
 */
function TickerInput({ id, value, onChange, onCommit, placeholder = "e.g. AAPL" }) {
  const [open, setOpen] = useState(false);
  const [cursor, setCursor] = useState(0);
  const wrapRef = useRef(null);
  const matches = matchTickers(value);

  // Clicking outside should dismiss the list — without this it stays open and
  // covers the fields below it.
  useEffect(() => {
    function onDocClick(e) {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  function pick(symbol) {
    if (onCommit) onCommit(symbol);
    else onChange(symbol);
    setOpen(false);
  }

  function handleKeyDown(e) {
    // With no list open, Enter still has to commit whatever was typed —
    // otherwise a ticker not in the curated list could never be added.
    if (onCommit && e.key === "Enter" && (!open || matches.length === 0)) {
      e.preventDefault();
      onCommit(value);
      return;
    }
    if (!open || matches.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setCursor((c) => (c + 1) % matches.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setCursor((c) => (c - 1 + matches.length) % matches.length);
    } else if (e.key === "Enter") {
      // No <form> here, so Enter has no default submit to suppress — it just
      // accepts the highlighted suggestion.
      e.preventDefault();
      pick(matches[cursor].symbol);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="relative" ref={wrapRef}>
      <Input
        id={id}
        className="font-mono uppercase"
        value={value}
        onChange={(e) => {
          onChange(e.target.value.toUpperCase());
          setOpen(true);
          setCursor(0);
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        autoComplete="off"
        role="combobox"
        aria-expanded={open}
        aria-autocomplete="list"
      />
      {open && matches.length > 0 && (
        <ul
          role="listbox"
          className="absolute z-20 left-0 right-0 mt-1 bg-popover text-popover-foreground rounded-md shadow-lg border overflow-hidden max-h-60 overflow-y-auto"
        >
          {matches.map((t, i) => (
            <li key={t.symbol} role="option" aria-selected={i === cursor}>
              <button
                onMouseEnter={() => setCursor(i)}
                onClick={() => pick(t.symbol)}
                className={cn(
                  "w-full text-left px-3 py-2 flex items-baseline justify-between gap-2 transition-colors",
                  i === cursor && "bg-accent text-accent-foreground",
                )}
              >
                <span className="font-mono text-xs">{t.symbol}</span>
                <span className="text-xs text-graphite truncate">{t.name}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const DEFAULTS = {
  ticker: "AAPL",
  start: "2020-01-01",
  end: "2024-01-01",
  strategy: "momentum",
  transaction_cost: 0.001,
  // Costs: "flat" uses transaction_cost; "us" / "india" use that market's
  // charges plus slippage (backend/fees.py).
  cost_model: "flat",
  slippage_bps: 2,
  // Rupees in each stock; when set, Indian listings also pay the flat DP
  // charge on each sale as a share of it. Empty leaves it out.
  trade_size_inr: null,
  // Short positions (backend schemas.SIDES): "auto" holds cash instead of
  // going short on .NS and .BO listings, which a retail investor in India
  // cannot short overnight; "long" does so everywhere; "both" never.
  sides: "auto",
  // Momentum
  momentum_lookback: 20,
  ma_window: 50,
  momentum_threshold: 0.02,
  // MACD
  macd_fast: 12,
  macd_slow: 26,
  macd_signal: 9,
  // Bollinger
  bb_window: 20,
  bb_std: 2.0,
  // Your own rule (strategy "rules"); sent only with that strategy.
  rule: DEFAULT_RULE,
  // Risk overlays — null means the limit is off, which is the default so the
  // baseline result is the strategy itself rather than the strategy plus a
  // stop nobody chose.
  stop_loss: null,
  take_profit: null,
  sizing: "fixed",
  target_vol: 0.15,
  vol_window: 20,
  max_leverage: 2.0,
  // Portfolio mode. `mode` is client-only — it selects which endpoint to call
  // and is never sent, since the two requests have different shapes.
  mode: "single",
  tickers: ["AAPL", "MSFT"],
  weighting: "equal",
  weight_window: 60,
  max_weight: 1.0,
};

// Server cap in PortfolioRequest. Beyond this the legs table stops being
// readable and each one costs a data fetch plus a full backtest.
const MAX_TICKERS = 10;

const STRATEGIES = [
  {
    id: "momentum",
    label: "Momentum",
    blurb: "Rides trends — buys strength above the moving average.",
  },
  {
    id: "macd",
    label: "MACD",
    blurb: "Trend following on the gap between two exponential averages.",
  },
  {
    id: "bollinger",
    label: "Bollinger",
    blurb: "Mean reversion — fades moves outside the volatility envelope.",
  },
  {
    id: "rules",
    label: "Own rule",
    blurb: "Your own entry and exit conditions, built from common indicators.",
  },
];

/** Which numeric inputs belong to which strategy. */
const FIELDS = {
  momentum: [
    { key: "momentum_lookback", label: "Lookback", range: "5–200", min: 5, max: 200, step: 1,
      tip: "How many days of rate-of-change the signal is measured over. Shorter reacts faster and trades more." },
    { key: "ma_window", label: "MA Window", range: "5–300", min: 5, max: 300, step: 1,
      tip: "The trend filter. A position only opens while price is above this moving average." },
    { key: "momentum_threshold", label: "Threshold", range: "0–1", min: 0, max: 1, step: 0.005,
      tip: "Minimum momentum before a trade triggers. 0.02 means the 2% move must be cleared." },
  ],
  macd: [
    { key: "macd_fast", label: "Fast EMA", range: "2–100", min: 2, max: 100, step: 1,
      tip: "The shorter exponential average. Must be below the slow one or the signal inverts." },
    { key: "macd_slow", label: "Slow EMA", range: "3–200", min: 3, max: 200, step: 1,
      tip: "The longer exponential average. The gap between the two is the MACD line." },
    { key: "macd_signal", label: "Signal EMA", range: "2–100", min: 2, max: 100, step: 1,
      tip: "Smoothing applied to the MACD line itself. Crossings of it are what trade." },
  ],
  bollinger: [
    { key: "bb_window", label: "Window", range: "5–200", min: 5, max: 200, step: 1,
      tip: "Bars used for the moving average at the centre of the envelope." },
    { key: "bb_std", label: "Std Dev", range: "0.5–4", min: 0.5, max: 4, step: 0.25,
      tip: "How wide the bands sit. Higher means fewer, more extreme trades." },
  ],
  // A rule's numbers live in the rule builder, not in Tuning.
  rules: [],
};

// `htmlFor` ties the label to its input, so screen readers announce it and
// clicking the label focuses the field. Pass it whenever the field wraps a
// single input.
function Field({ label, htmlFor, hint, tip, range, children }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="flex items-center gap-1.5">
        <Label htmlFor={htmlFor} className="eyebrow">{label}</Label>
        {tip && <Tooltip label={tip} align="start" />}
        {range && (
          <span className="ml-auto text-2xs font-mono text-faint whitespace-nowrap">{range}</span>
        )}
      </span>
      <div className="mt-auto">{children}</div>
      {hint && <p className="text-xs text-faint leading-relaxed">{hint}</p>}
    </div>
  );
}

const inputClass = "font-mono";

/** An inline validation message, in the loss colour, under the field it names. */
function FieldError({ children }) {
  return (
    <p role="alert" className="text-xs text-loss bg-loss/10 border-l-2 border-loss px-3 py-2 rounded-r-sm">
      {children}
    </p>
  );
}

/** Segmented control. Every either/or choice in this panel is one of these. */
function Segmented({ value, onChange, options, columns }) {
  return (
    <div
      role="group"
      className={cn(
        "grid gap-1 bg-muted rounded-md p-1",
        columns === 4 ? "grid-cols-2 sm:grid-cols-4 lg:grid-cols-2" : columns === 3 ? "grid-cols-3" : "grid-cols-2",
      )}
    >
      {options.map((o) => (
        <button
          key={o.id}
          onClick={() => onChange(o.id)}
          aria-pressed={value === o.id}
          className={cn(
            "text-xs font-medium py-1.5 rounded-sm transition-colors",
            value === o.id
              ? "bg-card text-foreground shadow-sm border"
              : "text-graphite hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/**
 * Collapsible group.
 *
 * A first run is a strategy, a ticker and two dates. Everything else — the
 * strategy's own parameters, costs, portfolio mode, risk overlays — lives in
 * one closed fold, so the panel a new reader sees has three decisions in it.
 *
 * `badge` is what makes closing it safe: the fold still says how many of its
 * settings are no longer at their default, so nothing can be silently
 * affecting a result from inside a box you cannot see.
 */
function Section({ title, badge, defaultOpen = false, children }) {
  const [open, setOpen] = useState(defaultOpen);
  const off = useReducedMotion();
  return (
    <Collapsible open={open} onOpenChange={setOpen} className="border-t border-border pt-4">
      <CollapsibleTrigger asChild>
        <button className="w-full flex items-center gap-2 py-1 -my-1 text-left group rounded-sm">
          <span className="text-xs font-semibold text-foreground uppercase tracking-wider flex-1">
            {title}
          </span>
          {badge > 0 && (
            <Badge variant="outline" className="font-mono text-2xs text-pencil border-pencil/40 px-1.5 py-0">
              {badge}
            </Badge>
          )}
          <ChevronRight
            aria-hidden="true"
            className={cn(
              "size-3.5 text-faint group-hover:text-foreground transition-transform duration-200",
              open && "rotate-90",
            )}
          />
        </button>
      </CollapsibleTrigger>
      <AnimatePresence initial={false}>
        {open && (
          <CollapsibleContent forceMount asChild>
            <m.div
              initial={off ? false : { height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={off ? undefined : { height: 0, opacity: 0 }}
              transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
              className="overflow-hidden"
            >
              <div className="flex flex-col gap-4 mt-4">{children}</div>
            </m.div>
          </CollapsibleContent>
        )}
      </AnimatePresence>
    </Collapsible>
  );
}

/** A labelled group inside the fold. */
function Group({ title, children }) {
  return (
    <div className="flex flex-col gap-4 border-t border-border pt-4 first:border-t-0 first:pt-0">
      <span className="eyebrow">{title}</span>
      {children}
    </div>
  );
}

/** Chip list of tickers, added through the same autocomplete as single mode. */
function TickerListInput({ tickers, onChange }) {
  const [draft, setDraft] = useState("");
  const full = tickers.length >= MAX_TICKERS;

  function add(symbol) {
    const clean = symbol.trim().toUpperCase();
    if (!clean) return;
    // Holding a name twice is a bigger position, not a second holding — the
    // server rejects it, so the UI should never let it be built.
    if (tickers.includes(clean)) {
      setDraft("");
      return;
    }
    if (full) return;
    onChange([...tickers, clean]);
    setDraft("");
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-1.5">
        {tickers.map((t) => (
          <span
            key={t}
            className="inline-flex items-center gap-1 bg-muted rounded-sm pl-2 pr-1 py-1 text-xs font-mono text-foreground"
          >
            {t}
            <button
              onClick={() => onChange(tickers.filter((x) => x !== t))}
              // Two is the minimum the server accepts; removing below that
              // would build a request that can only fail.
              disabled={tickers.length <= 2}
              aria-label={`Remove ${t}`}
              className="text-graphite hover:text-loss disabled:opacity-30 disabled:hover:text-graphite rounded-sm"
            >
              <X className="size-3" aria-hidden="true" />
            </button>
          </span>
        ))}
      </div>

      {full ? (
        <p className="text-xs text-faint">Maximum of {MAX_TICKERS} holdings reached.</p>
      ) : (
        <TickerInput value={draft} onChange={setDraft} onCommit={add} placeholder="Add a ticker" />
      )}
    </div>
  );
}

/** Percent-facing input over a fraction-valued field, with an on/off toggle. */
function LimitField({ label, hint, value, onChange, defaultPct }) {
  const enabled = value !== null && value !== undefined;
  const id = `limit-${label.replace(/\s+/g, "-").toLowerCase()}`;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <Checkbox
          id={id}
          checked={enabled}
          onCheckedChange={(checked) => onChange(checked ? defaultPct / 100 : null)}
        />
        <Label htmlFor={id} className="text-xs font-medium text-graphite uppercase tracking-wider cursor-pointer">
          {label}
        </Label>
      </div>
      {enabled && (
        <>
          <div className="relative">
            <Input
              type="number"
              className="font-mono pr-7"
              // Users think in percent; the API takes a fraction.
              value={(value * 100).toFixed(2).replace(/\.?0+$/, "")}
              min={0.1}
              max={90}
              step={0.5}
              onChange={(e) => onChange(Number(e.target.value) / 100)}
            />
            <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-graphite font-mono">%</span>
          </div>
          {hint && <p className="text-xs text-faint">{hint}</p>}
        </>
      )}
    </div>
  );
}

export default function ConfigPanel({ params, setParams, onRun, loading, ruleTools = null }) {
  const strategy = params.strategy || "momentum";
  const active = STRATEGIES.find((s) => s.id === strategy) || STRATEGIES[0];
  const macdInverted = strategy === "macd" && params.macd_fast >= params.macd_slow;

  // Mirrors the server-side rule. A target no further than the stop closes on
  // noise before the trade has a chance to work.
  const targetTooTight =
    params.stop_loss != null &&
    params.take_profit != null &&
    params.take_profit <= params.stop_loss;

  const mode = params.mode || "single";

  // A cap below 1/N cannot fill the book, so the weights would sum to less
  // than 1 and understate every return. The server rejects it too.
  const minWeightCap = (1 / Math.max(params.tickers.length, 1)).toFixed(3);
  const capTooSmall =
    mode === "portfolio" &&
    params.weighting === "inverse_vol" &&
    params.max_weight * params.tickers.length < 1;

  // The range spelled out in words beside the pickers, which show dates in the
  // browser's locale (06/01 is January to some readers and June to others).
  const range = describeRange(params.start, params.end);
  const activePreset = matchingPreset(params.start, params.end);

  const blocked = Boolean(range.problem) || macdInverted || targetTooTight || capTooSmall;

  // What a collapsed section reports about itself. Counted against DEFAULTS so
  // the badge means "you changed this", not "this field exists".
  const advancedBadge =
    (params.stop_loss != null ? 1 : 0) +
    (params.take_profit != null ? 1 : 0) +
    (params.sizing !== DEFAULTS.sizing ? 1 : 0) +
    FIELDS[strategy].filter((f) => params[f.key] !== DEFAULTS[f.key]).length +
    (params.transaction_cost !== DEFAULTS.transaction_cost || (params.cost_model || "flat") !== "flat" ? 1 : 0) +
    (strategy !== "rules" && (params.sides || "auto") !== DEFAULTS.sides ? 1 : 0) +
    (mode !== "single" ? 1 : 0) +
    (mode === "portfolio" && params.weighting !== DEFAULTS.weighting ? 1 : 0);

  function handleChange(key, value) {
    setParams((p) => ({ ...p, [key]: value }));
  }

  function reset() {
    setParams(DEFAULTS);
  }

  // The first error that blocks the run, in the order the fields appear.
  // Repeating it beside the button matters because the offending field can be
  // inside a section the user has since collapsed.
  const tradeSizeTooSmall =
    ["india", "auto"].includes(params.cost_model) &&
    params.trade_size_inr != null &&
    params.trade_size_inr < costTable.min_trade_size_inr;
  const blocker = range.problem
    ? range.problem
    : macdInverted
    ? "Fast EMA must be shorter than the slow EMA."
    : targetTooTight
      ? "Take profit must be further from entry than the stop loss."
      : capTooSmall
        ? `Max weight must be at least ${minWeightCap} for ${params.tickers.length} holdings.`
        : tradeSizeTooSmall
          ? `Money in each stock must be at least ₹${costTable.min_trade_size_inr.toLocaleString("en-IN")}.`
          : null;

  return (
    // Split into a scrolling body and a pinned footer. Previously the Run
    // button was the last child of the scroll area, so on a laptop opening the
    // risk section pushed the app's primary action out of sight — you had to
    // scroll a sidebar to find the button that does the thing.
    <aside className="w-full lg:w-[21rem] lg:flex-shrink-0 sheet flex flex-col lg:sticky lg:top-[4.5rem] lg:max-h-[calc(100vh-6rem)] overflow-hidden">
      <div className="flex flex-col gap-5 p-5 lg:overflow-y-auto lg:flex-1">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-display text-lg font-semibold text-foreground">Set-up</h2>
          <Button variant="ghost" size="sm" onClick={reset} className="text-graphite -mr-2">
            <RotateCcw className="size-3.5" aria-hidden="true" /> Reset
          </Button>
        </div>

        {/* Strategy picker */}
        <div className="flex flex-col gap-2">
          <span className="eyebrow">Strategy</span>
          <Segmented
            columns={4}
            value={strategy}
            onChange={(v) => handleChange("strategy", v)}
            options={STRATEGIES.map((s) => ({ id: s.id, label: s.label }))}
          />
          <p className="text-xs text-faint leading-relaxed">{active.blurb}</p>
        </div>

        {strategy === "rules" && ruleTools}
        {strategy === "rules" && (
          <RuleBuilder rule={params.rule} onChange={(rule) => handleChange("rule", rule)} />
        )}

        {mode === "single" ? (
          <Field label="Ticker" htmlFor="cfg-ticker" tip="Any symbol yfinance accepts — the suggestion list is only a shortcut, not a limit.">
            <TickerInput
              id="cfg-ticker"
              value={params.ticker}
              onChange={(v) => handleChange("ticker", v)}
            />
          </Field>
        ) : (
          <Field
            label={`Holdings (${params.tickers.length})`}
            hint="The same strategy runs on each, then the legs are combined"
          >
            <TickerListInput
              tickers={params.tickers}
              onChange={(v) => handleChange("tickers", v)}
            />
          </Field>
        )}

        <div className="grid grid-cols-2 gap-3">
          <Field label="Start" htmlFor="cfg-start">
            <Input
              id="cfg-start"
              type="date"
              className={inputClass}
              value={params.start}
              onChange={(e) => handleChange("start", e.target.value)}
            />
          </Field>
          <Field label="End" htmlFor="cfg-end">
            <Input
              id="cfg-end"
              type="date"
              className={inputClass}
              value={params.end}
              onChange={(e) => handleChange("end", e.target.value)}
            />
          </Field>
        </div>

        <div className="-mt-2 flex flex-col gap-2">
          <div role="group" aria-label="Date range presets" className="flex gap-1">
            {PRESETS.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setParams((prev) => ({ ...prev, ...presetRange(p.years) }))}
                aria-pressed={activePreset === p.id}
                aria-label={`Last ${p.years} year${p.years === 1 ? "" : "s"}`}
                className={cn(
                  "flex-1 text-2xs font-mono py-1 rounded-sm border transition-colors",
                  activePreset === p.id
                    ? "bg-card text-foreground border-foreground/30 shadow-sm"
                    : "border-border text-graphite hover:text-foreground",
                )}
              >
                {p.label}
              </button>
            ))}
          </div>
          {range.words && (
            <p data-testid="range-words" className="text-xs text-graphite leading-relaxed">
              <span className="text-foreground">{range.words}</span>
              {range.span && <span className="text-faint"> · {range.span}</span>}
            </p>
          )}
        </div>

        <Section title="Advanced" badge={advancedBadge}>
          <Group title="Tuning">
            {/* Two-up: these hold two or three characters, and a full-width box
                for "20" wastes a row each. Matches the Start/End pair above. */}
            <div className="grid grid-cols-2 gap-x-3 gap-y-4">
              {FIELDS[strategy].map((f) => (
                <Field key={f.key} label={f.label} tip={f.tip} range={f.range}>
                  <Input
                    type="number"
                    className={inputClass}
                    value={params[f.key]}
                    min={f.min}
                    max={f.max}
                    step={f.step}
                    onChange={(e) => handleChange(f.key, Number(e.target.value))}
                  />
                </Field>
              ))}
            </div>

            {macdInverted && (
              <FieldError>Fast EMA must be shorter than the slow EMA.</FieldError>
            )}

            {/* An own rule names its direction in the rule builder. */}
            {strategy !== "rules" && (
              <Field
                label="Short positions"
                tip="Momentum, MACD and Bollinger can bet on a fall as well as a rise. A retail investor in India cannot hold a short in a stock overnight (only through F&O, which Finertia does not model), so By market holds cash instead on .NS and .BO stocks and allows shorts on the rest."
              >
                <Segmented
                  value={params.sides || "auto"}
                  onChange={(v) => handleChange("sides", v)}
                  options={[
                    { id: "auto", label: "By market" },
                    { id: "long", label: "Long only" },
                    { id: "both", label: "Long & short" },
                  ]}
                  columns={3}
                />
              </Field>
            )}

            <Field label="Costs" tip="Flat charges the cost you type on every trade. United States and India charge that market's real fees and taxes, plus your slippage estimate. Auto picks the market from each ticker: .NS and .BO are Indian, the rest US.">
              <Segmented
                value={params.cost_model || "flat"}
                onChange={(v) => handleChange("cost_model", v)}
                options={[
                  { id: "flat", label: "Flat" },
                  { id: "auto", label: "Auto" },
                  { id: "us", label: "United States" },
                  { id: "india", label: "India" },
                ]}
                columns={4}
              />
            </Field>

            {(params.cost_model || "flat") !== "flat" ? (
              <CostModelField
                model={params.cost_model}
                slippageBps={params.slippage_bps ?? 2}
                onSlippage={(v) => handleChange("slippage_bps", v)}
                tradeSizeInr={params.trade_size_inr ?? null}
                onTradeSize={(v) => handleChange("trade_size_inr", v)}
                inputClass={inputClass}
              />
            ) : feature("cost-in-bps") ? (
              // Entered in basis points, the unit the results report it in; the
              // API still takes a fraction, so 10 bps is sent as 0.001.
              <Field
                label="Transaction cost (bps)"
                htmlFor="transaction-cost"
                tip="Charged on turnover each time the position changes, in basis points: 10 bps is 0.1% per trade. Set it to zero and a strategy that trades every day will look far better than it is."
              >
                <Input
                  id="transaction-cost"
                  type="number"
                  className={inputClass}
                  value={Number((params.transaction_cost * 10000).toFixed(2))}
                  step={5}
                  min={0}
                  onChange={(e) => handleChange("transaction_cost", Number(e.target.value) / 10000)}
                />
              </Field>
            ) : (
              <Field
                label="Transaction cost"
                tip="Charged on turnover each time the position changes. A fraction, not a percent: 0.001 is 0.1% per trade. Set it to zero and a strategy that trades every day will look far better than it is."
              >
                <Input
                  type="number"
                  className={inputClass}
                  value={params.transaction_cost}
                  step={0.0005}
                  min={0}
                  onChange={(e) => handleChange("transaction_cost", Number(e.target.value))}
                />
              </Field>
            )}
          </Group>

          <Group title="Universe">
            <Segmented
              value={mode}
              onChange={(v) => handleChange("mode", v)}
              options={[
                { id: "single", label: "One ticker" },
                { id: "portfolio", label: "Portfolio" },
              ]}
            />
            <p className="text-xs text-faint leading-relaxed">
              {mode === "portfolio"
                ? "The same strategy runs on each holding, then the legs are combined. Pick the holdings at the top."
                : "One symbol. Switch to a portfolio to run the strategy across several and combine them."}
            </p>
          </Group>

          {mode === "portfolio" && (
            <Group title="Weighting">
              <Segmented
                value={params.weighting}
                onChange={(v) => handleChange("weighting", v)}
                options={[
                  { id: "equal", label: "Equal" },
                  { id: "inverse_vol", label: "Inverse vol" },
                ]}
              />
              <p className="text-xs text-faint leading-relaxed">
                {params.weighting === "inverse_vol"
                  ? "Quieter names get more of the book, so no single volatile holding dominates the portfolio's risk."
                  : "1/N in each name, rebalanced every bar back to target."}
              </p>

              {params.weighting === "inverse_vol" && (
                <>
                  <Field label="Weight window" hint="Trailing bars used to measure volatility">
                    <Input
                      type="number"
                      className={inputClass}
                      value={params.weight_window}
                      min={2}
                      max={250}
                      step={1}
                      onChange={(e) => handleChange("weight_window", Number(e.target.value))}
                    />
                  </Field>
                  <Field
                    label="Max weight"
                    hint={`Cap per holding — at least ${minWeightCap} for ${params.tickers.length} names`}
                  >
                    <Input
                      type="number"
                      className={inputClass}
                      value={params.max_weight}
                      min={0.05}
                      max={1}
                      step={0.05}
                      onChange={(e) => handleChange("max_weight", Number(e.target.value))}
                    />
                  </Field>
                  {capTooSmall && (
                    <FieldError>
                      A cap of {params.max_weight} cannot fill a book of {params.tickers.length}{" "}
                      holdings — it must be at least {minWeightCap}.
                    </FieldError>
                  )}
                </>
              )}
            </Group>
          )}

          {/* Risk overlays — independent of the strategy above, and off by
              default. */}
          <Group title="Risk & sizing">
            <p className="text-xs text-faint leading-relaxed -mt-1">
              Applied on top of whichever strategy is selected. Leave these off to
              see the strategy on its own.
            </p>

            <LimitField
              label="Stop loss"
              hint="Flatten once the trade is down this much from entry"
              value={params.stop_loss}
              onChange={(v) => handleChange("stop_loss", v)}
              defaultPct={5}
            />

            <LimitField
              label="Take profit"
              hint="Flatten once the trade is up this much from entry"
              value={params.take_profit}
              onChange={(v) => handleChange("take_profit", v)}
              defaultPct={15}
            />

            {targetTooTight && (
              <FieldError>Take profit must be further from entry than the stop loss.</FieldError>
            )}

            <div className="flex flex-col gap-2">
              <span className="eyebrow">Position sizing</span>
              <Segmented
                value={params.sizing}
                onChange={(v) => handleChange("sizing", v)}
                options={[
                  { id: "fixed", label: "Fixed" },
                  { id: "vol_target", label: "Vol target" },
                ]}
              />
              <p className="text-xs text-faint leading-relaxed">
                {params.sizing === "vol_target"
                  ? "Scales exposure so realised volatility sits near the target — smaller in turbulent markets, larger in calm ones."
                  : "Full exposure whenever a signal is on."}
              </p>
            </div>

            {params.sizing === "vol_target" && (
              <>
                <Field label="Target volatility" hint="Annualised, e.g. 0.15 = 15%">
                  <Input
                    type="number"
                    className={inputClass}
                    value={params.target_vol}
                    min={0.01}
                    max={2}
                    step={0.01}
                    onChange={(e) => handleChange("target_vol", Number(e.target.value))}
                  />
                </Field>
                <Field label="Vol window" hint="Trailing bars used to measure it (2–250)">
                  <Input
                    type="number"
                    className={inputClass}
                    value={params.vol_window}
                    min={2}
                    max={250}
                    step={1}
                    onChange={(e) => handleChange("vol_window", Number(e.target.value))}
                  />
                </Field>
                <Field label="Max leverage" hint="Cap on the size multiplier">
                  <Input
                    type="number"
                    className={inputClass}
                    value={params.max_leverage}
                    min={0.1}
                    max={5}
                    step={0.1}
                    onChange={(e) => handleChange("max_leverage", Number(e.target.value))}
                  />
                </Field>
              </>
            )}
          </Group>
        </Section>
      </div>

      {/* Pinned. Never scrolls out of reach, whatever is open above it. */}
      <div className="flex-shrink-0 border-t border-border bg-card p-4">
        {blocker && (
          <p role="alert" className="text-xs text-loss mb-2.5 leading-relaxed">{blocker}</p>
        )}
        <Button onClick={onRun} disabled={loading || blocked} className="w-full" size="lg">
          {loading ? (
            <>
              <Spinner /> Running…
            </>
          ) : mode === "portfolio" ? (
            "Run portfolio"
          ) : (
            `Run backtest on ${params.ticker || "…"}`
          )}
        </Button>
      </div>
    </aside>
  );
}

export { DEFAULTS, STRATEGIES };
