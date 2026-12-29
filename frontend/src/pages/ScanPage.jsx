import React, { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { listAlerts, listRules, listWatchlists, runScan } from "../api";
import Alerts from "../components/Alerts";
import { DEFAULTS, STRATEGIES } from "../components/ConfigPanel";
import Watchlists from "../components/Watchlists";
import { decodeParams } from "../utils/permalink";
import Spinner from "../components/Spinner";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

/**
 * Index scan: the set-up from the workspace, run on every stock in an index.
 *
 * The page's job is the comparison a single backtest cannot make — on how
 * many of these stocks did it work, and is that more than luck — so the
 * summary leads with the count that beat holding next to the count chance
 * alone would give. The table is there to look inside, not to pick from.
 */

export const UNIVERSES = [
  { id: "nifty50", label: "Nifty 50" },
  { id: "nifty50_history", label: "Nifty 50, members at the time" },
  { id: "niftynext50", label: "Nifty Next 50" },
  { id: "niftynext50_history", label: "Nifty Next 50, members at the time" },
  { id: "nasdaq100", label: "Nasdaq-100" },
  { id: "sp500", label: "S&P 500", slow: true },
];

const COLUMNS = [
  ["ticker", "Stock", "text"],
  ["total_return", "Return", "pct"],
  ["hold_total_return", "Holding it", "pct"],
  ["sharpe_ratio", "Sharpe", "num"],
  ["sharpe_vs_hold", "Sharpe vs holding", "num"],
  ["max_drawdown", "Worst fall", "pct"],
  ["num_trades", "Trades", "int"],
  ["p_value", "p", "p"],
];

// The working paper that measured the today's-list shortcut, in plain words with
// the PDF linked. Opened in a new tab so the scan's results stay on screen.
export const PAPER_URL = "/writeup/paper";

const year = (d) => String(d || "").slice(0, 4);

// Today's list -> its "members at the time" counterpart, where one exists.
export const HISTORY_OF = { nifty50: "nifty50_history", niftynext50: "niftynext50_history" };

// What the paper measured closest to each of today's lists (planning/research/paper).
const MEASURED = {
  nifty50: "about 7 points a year for an equal-weight Nifty 50 over 2016\u20132025",
  niftynext50:
    "about 14 points a year for an equal-weight Nifty Next 50 over 2016\u20132025",
  sp500: "about 4 points a year for an equal-weight S&P 500",
  nasdaq100: "about 4 points a year for an equal-weight S&P 500 (the Nasdaq-100 itself was not measured)",
};

/** What the way the stocks were chosen does to the result, in one note. */
export function MembershipNote({ result, onPick }) {
  if (result.membership === "todays_list") {
    const history = HISTORY_OF[result.universe];
    const measured = MEASURED[result.universe];
    return (
      <p className="text-xs text-graphite mt-4 leading-relaxed max-w-prose border-l-2 border-warn pl-3" data-testid="membership-note">
        These are today&rsquo;s members ({result.universe_title}, list of {result.universe_as_of}), tested over
        past years. Companies that left the index are missing, and companies that joined later are counted
        before they earned their place, so past results look better than an investor at the time could have
        had.{measured && ` Our research measured this at ${measured}.`}{" "}
        {history && (
          <button type="button" className="text-pencil hover:underline" onClick={() => onPick(history)}>
            Scan the members at the time instead.
          </button>
        )}{" "}
        <a href={PAPER_URL} target="_blank" rel="noreferrer" className="text-pencil hover:underline">
          Read the paper
        </a>
      </p>
    );
  }
  if (result.membership === "point_in_time") {
    const gone = result.unpriced || [];
    const index = (result.universe_title || "").replace(/, members at the time$/, "") || "the index";
    return (
      <p className="text-xs text-graphite mt-4 leading-relaxed max-w-prose border-l-2 border-gain pl-3" data-testid="membership-note">
        Each company is tested only while it was in the {index}, so companies that later left are included
        and companies that joined later are not counted early.
        {gone.length > 0 &&
          ` ${gone.length} ${gone.length === 1 ? "member" : "members"} from this period can no longer be priced (merged or delisted): ${gone
            .map((u) => u.name)
            .join(", ")}. Their absence still flatters the result slightly.`}{" "}
        <a href={PAPER_URL} target="_blank" rel="noreferrer" className="text-pencil hover:underline">
          Why this matters
        </a>
      </p>
    );
  }
  return null;
}

const fmt = (kind, v) => {
  if (v === null || v === undefined) return "—";
  if (kind === "pct") return `${v >= 0 ? "+" : "−"}${Math.abs(v * 100).toFixed(1)}%`;
  if (kind === "num") return v.toFixed(2);
  if (kind === "p") return v.toFixed(3);
  return String(v);
};
const tone = (kind, v) =>
  kind === "pct" || kind === "num" ? (v > 0 ? "text-gain" : v < 0 ? "text-loss" : "") : "";

/** The headline sentence: the count, and what luck alone would give. */
export function scanSentence(s) {
  const luck = s.expected_by_chance;
  const base = `Beat holding the stock on ${s.beats_holding} of ${s.tested_against_holding}`;
  const chance =
    luck < 1 ? "chance alone would give less than one" : `chance alone would give about ${Number(luck.toFixed(1))}`;
  if (s.survives_correction > 0) {
    return `${base}; ${chance}. ${s.survives_correction} still ${s.survives_correction === 1 ? "stands" : "stand"} after correcting for testing ${s.tested_against_holding} stocks at once.`;
  }
  return `${base}; ${chance}. None stands after correcting for testing ${s.tested_against_holding} stocks at once.`;
}

export default function ScanPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const workspace = useMemo(
    () => location.state?.params || decodeParams(location.search) || DEFAULTS,
    [location.state, location.search]
  );
  // "" scans the workspace set-up as it came in; a saved rule's id swaps in
  // that rule (strategy "rules") and keeps the workspace's dates, costs and
  // risk settings.
  const [saved, setSaved] = useState([]);
  const [source, setSource] = useState("");
  useEffect(() => {
    listRules()
      .then((d) => setSaved(d.rules || []))
      .catch(() => setSaved([]));
  }, []);
  const chosen = saved.find((r) => r.id === source) || null;
  const params = useMemo(
    () => (chosen ? { ...workspace, strategy: "rules", rule: chosen.rule } : workspace),
    [workspace, chosen]
  );
  const [universe, setUniverse] = useState("nifty50");
  // The user's own lists; picking one sets universe to "watchlist".
  const [lists, setLists] = useState({ watchlists: [], max: 20, max_tickers: 50 });
  const [listId, setListId] = useState(null);
  useEffect(() => {
    listWatchlists()
      .then((d) => setLists({ max: 20, max_tickers: 50, ...d, watchlists: d.watchlists || [] }))
      .catch(() => {});
  }, []);
  // Evening alerts: a saved rule on one of the lists (components/Alerts).
  const [alertState, setAlertState] = useState({ alerts: [], max: 10, emails: false });
  useEffect(() => {
    listAlerts()
      .then((d) => setAlertState({ max: 10, emails: false, ...d, alerts: d.alerts || [] }))
      .catch(() => {});
  }, []);
  function pickList(id) {
    setListId(id);
    setUniverse(id ? "watchlist" : "nifty50");
  }
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  // "queued" while the scan waits for room on the server (backend/jobs.py).
  const [jobStatus, setJobStatus] = useState(null);
  const [error, setError] = useState(null);
  const [sort, setSort] = useState(["sharpe_ratio", -1]);

  const strategyLabel = chosen
    ? `Your rule “${chosen.name}”`
    : STRATEGIES.find((s) => s.id === params.strategy)?.label || params.strategy;

  // The membership note's link passes its list in directly, since the state
  // set beside the call has not landed yet when the scan starts.
  async function handleRun(target = universe, list = listId) {
    setRunning(true);
    setError(null);
    try {
      setJobStatus(null);
      setResult(await runScan({ ...params, mode: "single" }, target, list, setJobStatus));
    } catch (err) {
      setError(err.message || "The scan failed.");
    } finally {
      setRunning(false);
    }
  }

  const rows = useMemo(() => {
    if (!result) return [];
    const [key, dir] = sort;
    const ok = result.rows.filter((r) => r.status === "ok");
    return [...ok].sort((a, b) => {
      const x = a[key] ?? -Infinity;
      const y = b[key] ?? -Infinity;
      return (x > y ? 1 : x < y ? -1 : 0) * dir;
    });
  }, [result, sort]);
  const skipped = result ? result.rows.filter((r) => r.status !== "ok") : [];

  function open(ticker) {
    navigate("/dashboard", { state: { params: { ...params, mode: "single", ticker } } });
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <p className="eyebrow mb-2">Index scan</p>
      <h1 className="font-display text-display-sm font-semibold text-foreground">
        One set-up, every stock in an index
      </h1>
      <p className="text-sm text-graphite mt-2 max-w-prose leading-relaxed">
        <span className="text-foreground">{strategyLabel}</span>, {params.start} → {params.end}, with the
        costs and risk settings from your workspace.{" "}
        <Link to="/dashboard" state={{ params }} className="text-pencil hover:underline">
          Change the set-up
        </Link>
      </p>

      {saved.length > 0 && (
        <label className="flex flex-wrap items-center gap-2 mt-5 text-sm text-graphite">
          Scan
          <select
            aria-label="What to scan"
            value={source}
            onChange={(e) => {
              setSource(e.target.value);
              setResult(null);
            }}
            className="h-8 rounded-md border border-border bg-background px-2 text-sm text-foreground"
          >
            <option value="">the workspace set-up</option>
            {saved.map((r) => (
              <option key={r.id} value={r.id}>
                saved rule: {r.name}
              </option>
            ))}
          </select>
        </label>
      )}

      <div className="flex flex-wrap items-center gap-3 mt-6" role="group" aria-label="Index">
        {UNIVERSES.map((u) => (
          <button
            key={u.id}
            type="button"
            aria-pressed={universe === u.id}
            onClick={() => {
              setUniverse(u.id);
              setListId(null);
            }}
            className={cn(
              "tap-safe rounded-md border px-3 py-1.5 text-sm transition-colors",
              universe === u.id ? "border-pencil text-foreground bg-muted" : "border-border text-graphite hover:bg-muted/60"
            )}
          >
            {u.label}
          </button>
        ))}
        <Button onClick={() => handleRun()} disabled={running} className="ml-auto">
          {running ? <Spinner className="size-4" /> : null}
          {running ? "Scanning…" : "Run scan"}
        </Button>
      </div>
      <Watchlists
        lists={lists.watchlists}
        max={lists.max}
        maxTickers={lists.max_tickers}
        selectedId={listId}
        onSelect={(id) => {
          pickList(id);
          setResult(null);
        }}
        onChange={(watchlists) => {
          setLists((l) => ({ ...l, watchlists }));
          // Deleting a list deletes its alerts on the server; mirror that, and
          // pick up a rename.
          const byId = new Map(watchlists.map((w) => [w.id, w.name]));
          setAlertState((s) => ({
            ...s,
            alerts: s.alerts
              .filter((a) => byId.has(a.watchlist_id))
              .map((a) => ({ ...a, watchlist_name: byId.get(a.watchlist_id) })),
          }));
        }}
      />
      {running && jobStatus === "queued" && (
        <p className="text-xs text-graphite mt-3" role="status">
          Waiting in line: other scans and validations are running, and yours starts as soon as there is room.
        </p>
      )}
      {running && jobStatus !== "queued" && UNIVERSES.find((u) => u.id === universe)?.slow && (
        <p className="text-xs text-graphite mt-3" role="status">
          Five hundred stocks: this can take up to half a minute the first time, and a few seconds after that.
        </p>
      )}
      <p className="text-2xs text-faint mt-2">
        Counts as one run from your monthly allowance. Prices are the nightly copy; nothing is saved to
        your history.
      </p>

      {error && (
        <p className="text-sm text-loss mt-6" role="alert">
          {error}
        </p>
      )}

      {result && (
        <section className="mt-8" aria-labelledby="scan-summary">
          <div className="sheet p-6">
            <p className="eyebrow mb-2">
              {result.universe_title} · {result.summary.ran} stocks
              {result.summary.skipped ? ` · ${result.summary.skipped} skipped` : ""}
            </p>
            <h2 id="scan-summary" className="font-display text-xl font-semibold text-foreground text-balance">
              {scanSentence(result.summary)}
            </h2>
            <div className="flex flex-wrap gap-x-6 gap-y-2 text-2xs font-mono text-graphite mt-4">
              <span>made money on {result.summary.made_money}</span>
              <span>ahead of holding on {result.summary.ahead_of_holding}</span>
              <span>median Sharpe {fmt("num", result.summary.median_sharpe)}</span>
              <span>median vs holding {fmt("pct", result.summary.median_excess_return)}</span>
            </div>
            <p className="text-xs text-faint mt-4 leading-relaxed max-w-prose">
              &ldquo;Beat holding&rdquo; means the strategy&rsquo;s Sharpe ratio was above holding the same
              stock by more than a 5% test allows for chance. Test enough stocks and some pass by luck, which
              is why the count chance would give sits beside it. Past results on these stocks, not a
              forecast for any of them.
              {result.universe === "watchlist" &&
                " You chose these stocks, so the count describes them only, not the market they come from."}
            </p>
            <MembershipNote
              result={result}
              onPick={(history) => {
                setUniverse(history);
                setListId(null);
                setResult(null);
                handleRun(history, null);
              }}
            />
          </div>

          <div className="mt-5 overflow-x-auto -mx-4 sm:mx-0">
            <Table className="text-xs font-mono">
              <TableHeader>
                <TableRow>
                  {COLUMNS.map(([key, label, kind]) => (
                    <TableHead key={key} className={cn(kind !== "text" && "text-right")}>
                      <button
                        type="button"
                        className="hover:text-foreground"
                        onClick={() => setSort(([k, d]) => [key, k === key ? -d : -1])}
                        aria-label={`Sort by ${label}`}
                      >
                        {label}
                        {sort[0] === key ? (sort[1] > 0 ? " ↑" : " ↓") : ""}
                      </button>
                    </TableHead>
                  ))}
                  <TableHead>Beats holding</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((r) => (
                  <TableRow key={`${r.ticker}-${r.member_from || ""}`} data-testid="scan-row" className="cursor-pointer" onClick={() => open(r.ticker)}>
                    {COLUMNS.map(([key, , kind]) => (
                      <TableCell key={key} className={cn(kind !== "text" ? "text-right" : "text-foreground", tone(kind, r[key]))}>
                        {key === "ticker" ? (
                          <>
                            <button type="button" className="hover:underline" onClick={(e) => { e.stopPropagation(); open(r.ticker); }}>
                              {r.ticker}
                            </button>
                            {r.member_from && (
                              <span className="block text-2xs text-faint">
                                member {year(r.member_from)}&ndash;{r.member_to >= result.end ? "end" : year(r.member_to)}
                              </span>
                            )}
                          </>
                        ) : (
                          fmt(kind, r[key])
                        )}
                      </TableCell>
                    ))}
                    <TableCell className={cn("font-sans", r.survives_correction ? "text-gain" : r.beats_holding ? "text-warn" : "text-faint")}>
                      {r.survives_correction ? "yes, after correction" : r.beats_holding ? "yes, could be luck" : "no"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          {skipped.length > 0 && (
            <p className="text-2xs text-faint mt-3 leading-relaxed">
              Skipped: {skipped.map((r) => `${r.ticker} (${r.reason})`).join("; ")}.
            </p>
          )}
        </section>
      )}

      {/* Always shown, so a new member can find alerts; it says what is missing. */}
      <Alerts
        state={alertState}
        rule={chosen}
        list={lists.watchlists.find((l) => l.id === listId) || null}
        hasRules={saved.length > 0}
        hasLists={lists.watchlists.length > 0}
        onChange={(alerts) => setAlertState((s) => ({ ...s, alerts }))}
      />
    </div>
  );
}
