import React, { useState, useEffect, useRef } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, m, useReducedMotion } from "motion/react";
import { Link2, Check, Download, ScanLine, ClipboardList } from "lucide-react";
import ConfigPanel, { DEFAULTS, STRATEGIES } from "../components/ConfigPanel";
import SavedRules from "../components/SavedRules";
import { HeadlineMetrics, MoreMetrics } from "../components/MetricsGrid";
import MoreToggle from "../components/MoreToggle";
import useDisclosure from "../hooks/useDisclosure";
import EquityCurveChart from "../components/EquityCurveChart";
import DrawdownChart from "../components/DrawdownChart";
import TradesTable from "../components/TradesTable";
import ValidationPanel from "../components/ValidationPanel";
import MonthlyHeatmap from "../components/MonthlyHeatmap";
import RollingSharpeChart from "../components/RollingSharpeChart";
import RegimeTable from "../components/RegimeTable";
import BenchmarkTest from "../components/BenchmarkTest";
import CostSensitivity from "../components/CostSensitivity";
import AnnualReturnsChart from "../components/AnnualReturnsChart";
import PortfolioLegs from "../components/PortfolioLegs";
import RuleScorecard, {
  isCompleteScorecard, RuleComparison, KeptCardLine, KeptMismatch,
} from "../components/RuleScorecard";
import { ruleInWords } from "../lib/ruleWords";
import Spinner from "../components/Spinner";
import SampleStrategies from "../components/SampleStrategies";
import { sampleFor } from "../lib/samples";
import { Badge } from "@/components/ui/badge";
import { Rise, Stagger, StaggerItem, EASE_OUT } from "../components/motion";
import {
  runBacktest, validateStrategy, runPortfolio, validatePortfolio, getUsage, runScorecard, resumeScorecard,
} from "../api";
import { exportEquityCurve, exportTrades, exportMetrics } from "../utils/csv";
import { encodeParams, decodeParams, permalinkFor, shareLinkFor } from "../utils/permalink";
import { useToast } from "../hooks/useToast";
import { useAuth } from "../hooks/useAuth";
import { loadWorkspace, saveWorkspace, loadKeptCard, saveKeptCard } from "../lib/workspaceStore";
import { feature } from "../lib/features";
import { longOnly, setupDifferences, mismatchText } from "../lib/sameSetup";
import { withTickerHint } from "../lib/tickerHint";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";

const WF_TOAST = {
  held_up: ["Validation passed — the edge held up out-of-sample", "success"],
  weakened: ["Validation: edge weakened out-of-sample", "info"],
  overfit: ["Validation: these parameters are overfit", "error"],
  failed: ["Validation failed — no edge on unseen data", "error"],
  inconclusive: ["Validation inconclusive — no in-sample edge to test", "info"],
};

/** The one-word verdict for the results header, once validation has run. */
const WF_STAMP = {
  held_up: ["Held up", "gain"],
  weakened: ["Weakened", "warn"],
  overfit: ["Overfit", "loss"],
  failed: ["Failed", "loss"],
  inconclusive: ["Inconclusive", "faint"],
};

/** The scorecard covers Indian stocks only (backend fees.INDIAN_SUFFIXES). */
export const isIndianTicker = (t) => /\.(NS|BO)$/i.test(t || "");

// Moved to lib/sameSetup, where the comparison of two scorecards also reads it.
export { longOnly };

/** A scorecard job sent and not yet answered. */
const inFlight = (c) => Boolean(c) && ["starting", "queued", "running"].includes(c.status);
/** A scorecard with its result in hand; a "done" without one is still waiting. */
const finished = (c) => Boolean(c) && c.status === "done" && Boolean(c.result);

/**
 * What of the scorecard on screen to keep for the next visit: a finished one,
 * or a job still in flight with its id (it is already paid for, so the next
 * visit picks it up instead of offering to send it again). A job whose id is
 * not known yet, or one that failed, is not kept. `stored` is what the store
 * holds now: a finished card for the same run, saved by a poll that ran on
 * after the page was left, is never overwritten by the in-flight entry.
 */
export function scorecardToKeep(c, stored) {
  if (finished(c)) return c;
  if (!inFlight(c) || !c.jobId) return null;
  if (finished(stored) && stored.cfg === c.cfg) return stored;
  return { status: c.status === "starting" ? "queued" : c.status, jobId: c.jobId, cfg: c.cfg };
}

export default function DashboardPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const off = useReducedMotion();
  const uid = useAuth()?.user?.uid ?? null;
  // What this account left on screen last time it was here (memory only, see
  // workspaceStore). A re-run from History is a fresh start, so it ignores it.
  const fromHistory = Boolean(location.state?.params);
  const [kept] = useState(() => (fromHistory ? null : loadWorkspace(uid)));
  // Precedence: a re-run from History carries explicit state, which beats the
  // URL; then a shared permalink; then the config left here last; then the
  // defaults. The navbar's Workspace link has no query, so it lands on the
  // kept config rather than resetting it.
  const [params, setParams] = useState(
    () => location.state?.params || decodeParams(location.search) || kept?.params || DEFAULTS,
  );
  const [result, setResult] = useState(kept?.result ?? null);
  // The config that produced the result on screen, snapshotted at run time.
  // Validation reads from this, not the live config panel: the Validation tab
  // checks the run you are looking at, so clearing or editing the ticker box
  // afterwards cannot send a mismatched (or empty) request. Re-run to validate
  // a different set-up.
  const [ranParams, setRanParams] = useState(kept?.ranParams ?? null);
  const [loading, setLoading] = useState(false);
  // { message, status, action } — `action` ("run" | "validate") is what
  // failed, so the banner repeats that and not always the backtest.
  const [error, setError] = useState(null);

  const [tab, setTab] = useState(kept?.tab ?? "results");
  const [showDetail, , toggleDetail] = useDisclosure("finertia-results-detail");
  const [validation, setValidation] = useState(kept?.validation ?? null);
  const [validating, setValidating] = useState(false);
  // Where the validation job is: "queued" while it waits for room on the
  // server, then "running" (backend/jobs.py).
  const [jobStatus, setJobStatus] = useState(null);
  // `validating` is state, so two calls in the same event read it as false.
  // Radix Tabs 1.2 fires onValueChange on both mousedown and focus of one
  // click; without this, that click sent two validations (and spent two of a
  // free user's allowance).
  const validatingNow = useRef(false);
  const [copied, setCopied] = useState(false);
  // The rule's scorecard for the run on screen: { status, result?, error?,
  // jobId?, cfg }, where `cfg` is the ranParams it was asked for. A finished
  // one, or one still in flight with its job id, is kept for the next visit
  // (scorecardToKeep); an in-flight one is picked up again on return.
  const [scorecard, setScorecard] = useState(() => scorecardToKeep(kept?.scorecard, null));
  // The config a scorecard is being made for, so a double click (or Radix's
  // double event) never sends a second job — and a newer run can still ask.
  const scorecardFor = useRef(null);
  const resumeOnMount = useRef(scorecard);
  // The card kept by "Keep to compare", { result, cfg }: memory only, one at
  // a time, and read apart from the workspace so a History re-run or a course
  // link keeps it (brief 2026-12-31-compare-two-rules). Keeping, removing and
  // comparing send nothing; each card was paid for when it was made.
  const [keptCard, setKeptCard] = useState(() => loadKeptCard(uid));
  const keptFor = useRef(uid);
  useEffect(() => {
    // Another account (or none, after sign-out) never sees this one's card.
    if (keptFor.current === uid) return;
    keptFor.current = uid;
    setKeptCard(loadKeptCard(uid));
  }, [uid]);
  // The free plan's monthly validations, { limit, remaining }, or null when
  // the account has no cap (admin-granted) or the allowance is off. A hint
  // only; the API enforces the limit.
  const [allowance, setAllowance] = useState(null);

  useEffect(() => {
    if (!uid) return;
    let live = true;
    getUsage()
      .then((u) => {
        if (live && u.validations_limit > 0) {
          setAllowance({ limit: u.validations_limit, remaining: u.validations_remaining });
        }
      })
      // The counter is a hint; the API still answers the run itself.
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [uid]);

  // Keep the address bar in step with the config so a reload or a bookmark
  // preserves it. `replace` rather than `push` — every keystroke would
  // otherwise become a history entry and Back would crawl.
  useEffect(() => {
    navigate({ search: encodeParams(params) }, { replace: true });
  }, [params, navigate]);

  async function handleCopyLink() {
    // With share cards on, the link previews as this run's figures in a chat.
    const link = feature("share-cards") ? shareLinkFor(params) : permalinkFor(params);
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard access is denied outside a secure context. Showing the URL
      // is the useful fallback.
      showToast(link, "info");
    }
  }

  const isPortfolio = params.mode === "portfolio";

  // The results card reads its shape from the payload on screen, NOT from the
  // config panel beside it. Those two disagree the instant the mode toggle
  // moves: a single-asset payload has no `tickers`, a portfolio payload has no
  // `signals_summary`, and rendering either through the other's branch throws
  // rather than merely looking wrong.
  const resultIsPortfolio = Array.isArray(result?.tickers);

  // Switching mode invalidates the result outright — a basket is not the same
  // run as one ticker. Clearing it is what the empty state is for; leaving it
  // up would show a stale answer under a config that can no longer produce it.
  // Only on a change: on mount the mode is whatever the kept run had, and
  // clearing then would throw the restored result away.
  const mode = useRef(params.mode);
  useEffect(() => {
    if (mode.current === params.mode) return;
    mode.current = params.mode;
    setResult(null);
    setValidation(null);
    setRanParams(null);
    setScorecard(null);
  }, [params.mode]);

  // Keep what is on screen for the next visit. Results that arrive after the
  // user has left are saved by the handlers below, which still run unmounted.
  useEffect(() => {
    saveWorkspace(uid, {
      params, result, ranParams, validation, tab,
      scorecard: scorecardToKeep(scorecard, loadWorkspace(uid)?.scorecard),
    });
  }, [uid, params, result, ranParams, validation, tab, scorecard]);

  async function handleRun() {
    setError(null);
    setLoading(true);
    try {
      const data = isPortfolio ? await runPortfolio(params) : await runBacktest(params);
      // Saved first: if the user left mid-run, the state setters below land
      // on an unmounted page and only this survives to the next visit.
      saveWorkspace(uid, { result: data, ranParams: params, validation: null, tab: "results", scorecard: null });
      setResult(data);
      // A scorecard belongs to the run it was made for.
      setScorecard(null);
      // Freeze the config this result came from; validation will read it.
      setRanParams(params);
      // Previous validation belongs to the previous config.
      setValidation(null);
      setTab("results");
      const pct = (data.metrics.total_return * 100).toFixed(2);
      const subject = isPortfolio ? `${params.tickers.length}-name portfolio` : params.ticker;
      showToast(`${subject} complete — ${pct}% total return`, "success");
    } catch (err) {
      const message = withTickerHint(err.message || "Backtest failed.");
      setError({ message, status: err.status, action: "run" });
      showToast(message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function handleValidate() {
    if (validatingNow.current) return;
    validatingNow.current = true;
    setError(null);
    setValidating(true);
    setTab("validation");
    // Validate the run on screen, not the live config. Falls back to the
    // current params only if somehow called before a run (the tab is not
    // reachable in that state).
    const cfg = ranParams || params;
    const cfgIsPortfolio = cfg.mode === "portfolio";
    try {
      setJobStatus(null);
      const data = cfgIsPortfolio ? await validatePortfolio(cfg, setJobStatus) : await validateStrategy(cfg, setJobStatus);
      // Only onto the run it validated: if the user left, came back and ran
      // something else meanwhile, this answer is for a run no longer shown.
      if (loadWorkspace(uid)?.ranParams === cfg) saveWorkspace(uid, { validation: data, tab: "validation" });
      setValidation(data);
      if (typeof data.free_validations_remaining === "number") {
        setAllowance((a) => a && { ...a, remaining: data.free_validations_remaining });
      }
      const [msg, tone] = WF_TOAST[data.walk_forward.verdict] || WF_TOAST.inconclusive;
      showToast(msg, tone);
    } catch (err) {
      const message = err.message || "Validation failed.";
      setError({ message, status: err.status, action: "validate" });
      // Behind `calm-pro-wall`, the plan boundary on an unvalidated run is
      // said once, in the Validation panel, not also as a toast.
      if (!(feature("calm-pro-wall") && err.status === 402 && !validation)) showToast(message, "error");
    } finally {
      validatingNow.current = false;
      setValidating(false);
    }
  }

  async function handleScorecard() {
    // The run on screen, never the edited panel (as for validation).
    const cfg = ranParams || params;
    if (scorecardFor.current === cfg) return;
    setScorecard({ status: "starting", cfg });
    await followScorecard(cfg, (onStatus, onStart) => runScorecard(cfg, onStatus, onStart));
  }

  // Back on the page while the scorecard job sent last time is still going:
  // follow that job by its id (GET only, no new job and no second charge).
  useEffect(() => {
    const c = resumeOnMount.current;
    if (!inFlight(c) || !c.jobId || scorecardFor.current === c.cfg) return;
    followScorecard(c.cfg, (onStatus) => resumeScorecard(c.jobId, onStatus), { resumed: true });
    // Once, for what the store held on arrival.
  }, []);

  /**
   * Follow one scorecard job for `cfg` to its end. `job(onStatus, onStart)`
   * sends it (or, `resumed`, picks up one sent earlier). The handlers keep
   * running if the page is left, and write to the store only while `cfg` is
   * still the run there.
   */
  async function followScorecard(cfg, job, { resumed = false } = {}) {
    scorecardFor.current = cfg;
    // Only onto the run it was made for: a newer run, a mode switch or an
    // older job finishing late must not put this card on another result.
    const forThisRun = () => loadWorkspace(uid)?.ranParams === cfg;
    const storedHere = () => {
      const c = loadWorkspace(uid)?.scorecard;
      return c && c.cfg === cfg ? c : null;
    };
    const update = (next) => setScorecard((c) => (c && c.cfg === cfg ? { ...c, ...next, cfg } : c));
    let jobId = null;
    const onStart = (started) => {
      jobId = started.id;
      update({ jobId });
    };
    const onStatus = (status) => {
      // "done" is set only with the result in hand, below: a card marked
      // done before its result arrives would have nothing to show.
      if (status !== "queued" && status !== "running") return;
      update({ status });
      // Kept as it goes, so leaving now cannot lose a job already paid for.
      if (jobId && forThisRun() && !finished(storedHere())) {
        saveWorkspace(uid, { scorecard: { status, jobId, cfg } });
      }
    };
    // Drop an in-flight entry for this run from the store (never a finished card).
    const forget = () => {
      if (inFlight(storedHere())) saveWorkspace(uid, { scorecard: null });
    };
    try {
      const data = await job(onStatus, onStart);
      if (!isCompleteScorecard(data)) {
        forget();
        update({
          status: "error",
          error: { message: "The scorecard came back incomplete, so nothing is shown. Try again." },
        });
        return;
      }
      if (typeof data.free_validations_remaining === "number") {
        setAllowance((a) => a && { ...a, remaining: data.free_validations_remaining });
      }
      if (!forThisRun()) return;
      saveWorkspace(uid, { scorecard: { status: "done", result: data, cfg } });
      update({ status: "done", result: data });
    } catch (err) {
      if (resumed && err.status === 404) {
        // The server no longer has the job. If the first poll already got
        // its card, show that; otherwise back to the button, with no claim
        // either way about what was charged.
        const got = storedHere();
        if (finished(got)) {
          update({ status: "done", result: got.result });
        } else {
          forget();
          setScorecard((c) => (c && c.cfg === cfg ? null : c));
        }
        return;
      }
      forget();
      update({ status: "error", error: { message: err.message || "The scorecard could not be made.", status: err.status } });
    } finally {
      if (scorecardFor.current === cfg) scorecardFor.current = null;
    }
  }

  // Fills the panel only; the user presses Run, so choosing an example never
  // spends a run on its own.
  function handlePickSample(sample) {
    setParams(sample.params);
    showToast(`Loaded "${sample.title}". Press Run when you're ready.`, "info");
  }

  // The result card names the run it is showing, from the frozen config, so
  // editing the panel afterwards never rewrites the answer on screen.
  const shown = ranParams || params;
  function handleTab(next) {
    if (next === "validation" && !validation && !validating) {
      handleValidate();
      return;
    }
    setTab(next);
  }

  const scorecardBusy = Boolean(scorecard) && !finished(scorecard) && scorecard.status !== "error";
  const offerScorecard =
    Boolean(uid) && !resultIsPortfolio && shown.mode !== "portfolio" && isIndianTicker(shown.ticker);

  // "Keep to compare": the finished card on screen becomes the kept one, as it
  // is. Nothing is sent and nothing is recalculated.
  function handleKeep() {
    if (!finished(scorecard) || keptCard) return;
    const card = { result: scorecard.result, cfg: scorecard.cfg };
    saveKeptCard(uid, card);
    setKeptCard(card);
  }
  function handleRemoveKept() {
    saveKeptCard(uid, null);
    setKeptCard(null);
  }

  // How the kept card shows beside the run on screen. "self": the card on
  // screen is the kept one; "compare": a later card on the same set-up;
  // "mismatch": a later card on another set-up (no columns, say why);
  // "line": anything else, where one line says a card is kept.
  const current = offerScorecard && finished(scorecard) ? scorecard : null;
  let keptView = null;
  let keptDiffs = [];
  if (keptCard) {
    if (current && current.result === keptCard.result) keptView = "self";
    else if (current) {
      keptDiffs = setupDifferences(keptCard.cfg, current.cfg);
      keptView = keptDiffs.length ? "mismatch" : "compare";
    } else keptView = "line";
  }

  const strategyLabel =
    STRATEGIES.find((s) => s.id === (result?.strategy || shown.strategy))?.label || shown.strategy;
  const stamp = validation ? WF_STAMP[validation.walk_forward.verdict] || WF_STAMP.inconclusive : null;
  // A free user opening Validation meets the plan boundary, which is not an
  // error: with `calm-pro-wall` on, the empty panel carries the reason and
  // the way forward, instead of a red banner, a toast and the panel at once
  // (by-hand check, 23 Oct). With a validation already on screen the panel
  // is not shown, so the banner stays.
  const wallInPanel =
    feature("calm-pro-wall") && error?.action === "validate" && error.status === 402 && !validation;

  return (
    <div className="max-w-[96rem] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* The workspace shows no page title — you arrive to configure a run,
          not to read a header. But the document still needs one. */}
      <h1 className="sr-only">Backtest workspace</h1>
      <div className="flex flex-col lg:flex-row gap-6 items-stretch lg:items-start">
        <ConfigPanel
          params={params}
          setParams={setParams}
          onRun={handleRun}
          loading={loading}
          ruleTools={
            <SavedRules rule={params.rule} onLoad={(rule) => setParams((p) => ({ ...p, rule }))} />
          }
        />

        <div className="flex-1 min-w-0">
          {/* An error with no way forward is just an accusation. The button
              repeats the action that failed — except a 402, a monthly
              fair-use limit (runs, validations, basket size), where repeating
              can never succeed this month and the way forward is reading the
              limits. Nothing is for sale (DECISIONS 24 Nov). */}
          {error && !wallInPanel && (
            <Alert variant="destructive" className="mb-5">
              <AlertDescription className="flex flex-wrap items-center gap-x-4 gap-y-2">
                <span className="flex-1 min-w-[14rem]">{error.message}</span>
                {error.status === 402 ? (
                  <Button asChild variant="outline" size="sm">
                    <Link to="/limits">See the limits</Link>
                  </Button>
                ) : (
                  <Button variant="outline" size="sm" onClick={error.action === "validate" ? handleValidate : handleRun} disabled={loading || validating}>
                    Try again
                  </Button>
                )}
              </AlertDescription>
            </Alert>
          )}

          {/* A kept card that nothing below shows: one line, on any result
              (a US stock or a portfolio too) and on the empty panel after a
              mode switch, so it is never kept out of sight. */}
          {keptView === "line" && (
            <div className="mb-5">
              <KeptCardLine kept={keptCard} words={ruleInWords(keptCard.cfg)} onRemoveKept={handleRemoveKept} />
            </div>
          )}

          <AnimatePresence mode="wait" initial={false}>
            {!result && !loading && (
              <m.div
                key="empty"
                initial={off ? false : { opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, transition: { duration: 0.1 } }}
                transition={{ duration: 0.22, ease: EASE_OUT }}
                className="sheet border-2 border-dashed border-border shadow-none p-8 sm:p-10 flex flex-col items-start gap-4"
              >
                <p className="eyebrow">Nothing run yet</p>
                <h2 className="font-display text-display-sm font-semibold text-foreground max-w-2xl text-balance">
                  {isPortfolio
                    ? `Run the ${params.tickers.length}-name portfolio and see what comes back.`
                    : `Run ${params.ticker || "a ticker"} and see what comes back.`}
                </h2>
                <p className="text-sm text-graphite max-w-2xl leading-relaxed">
                  The set-up beside this is ready to go. You will get twelve metrics with confidence
                  intervals, an equity curve against buy-and-hold, and a plain statement of what the
                  result cannot tell you.
                </p>
                <div className="flex flex-wrap items-center gap-3 mt-1">
                  <Button onClick={handleRun}>{isPortfolio ? "Run portfolio" : "Run backtest"}</Button>
                  <Button asChild variant="outline">
                    <Link to="/demo">Look at a finished one</Link>
                  </Button>
                </div>
                {feature("onboarding") && (
                  <div className="w-full mt-4">
                    <p className="eyebrow mb-3">Or start from an example</p>
                    <SampleStrategies onPick={handlePickSample} />
                  </div>
                )}
              </m.div>
            )}

            {/* Shaped like the result it is replacing, so the page does not
                jump when it is swapped out. */}
            {loading && (
              <m.div
                key="loading"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0, transition: { duration: 0.1 } }}
                className="flex flex-col gap-3"
                aria-live="polite"
                aria-busy="true"
              >
                <div className="flex items-center gap-3 mb-1 text-graphite">
                  <Spinner className="text-pencil" />
                  <p className="text-sm">Fetching prices and computing signals…</p>
                </div>
                <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
                  {[0, 1, 2, 3].map((i) => (
                    <Skeleton key={i} className="h-[6.5rem] rounded-lg" />
                  ))}
                </div>
                <Skeleton className="h-14 rounded-lg" />
                <Skeleton className="h-64 rounded-lg" />
              </m.div>
            )}

            {result && !loading && (
              <m.div
                key="result"
                initial={off ? false : { opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.22, ease: EASE_OUT }}
                className="flex flex-col gap-5"
              >
                {feature("onboarding") && sampleFor(ranParams) && (
                  <p className="sheet border-l-2 border-l-pencil px-4 py-3 text-sm text-graphite leading-relaxed" data-testid="example-look-at">
                    <span className="font-semibold text-foreground">What to look at: </span>
                    {sampleFor(ranParams).look_at}
                  </p>
                )}
                {/* Header row: the run, named the way a report names its subject. */}
                <div className="flex items-end justify-between gap-4 flex-wrap">
                  <div className="min-w-0">
                    <div className="flex items-center gap-3 flex-wrap">
                      <h2 className="font-display text-display-sm font-semibold text-foreground tracking-tight">
                        {resultIsPortfolio ? result.tickers.join(" · ") : shown.ticker}
                      </h2>
                     <Badge variant="outline" className="font-mono text-2xs uppercase tracking-wider text-graphite">
                        {strategyLabel}
                      </Badge>
                      {stamp && (
                        <Badge size="sm" variant={stamp[1]}>
                          {stamp[0]}
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs font-mono text-graphite mt-1.5">
                      {result.start || shown.start} → {result.end || shown.end}
                      <span className="text-faint"> · </span>
                      {resultIsPortfolio
                        ? `${result.aligned_bars} bars shared by all ${result.tickers.length} holdings`
                        : `${result.signals_summary.long_days}d long · ${result.signals_summary.short_days}d short · ${result.signals_summary.flat_days}d flat`}
                      {!resultIsPortfolio && longOnly(shown) && (
                        <span data-testid="long-only-note"> · long only, shorts held as cash</span>
                      )}
                      <span className="text-faint"> · </span>
                      {(result.duration_ms / 1000).toFixed(2)}s
                    </p>
                    {/* The price source only matters when it is the fallback:
                        the last good copy served because Yahoo was down. */}
                    {result.data_source === "cache-stale" && (
                      <p className="text-2xs text-warn mt-1.5 leading-relaxed max-w-prose">
                        Prices came from the last good cached copy — the market data provider was
                        unreachable, so the most recent sessions may be missing from this run.
                      </p>
                    )}
                  </div>
                  <div className="flex flex-col items-end">
                  {offerScorecard && (
                    <div className="flex flex-wrap items-center justify-end gap-x-2" data-testid="scorecard-offer">
                      <span className="text-2xs text-faint" data-testid="scorecard-cost-note">
                        Uses 1 validation and 1 run.
                      </span>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="text-graphite"
                        onClick={handleScorecard}
                        disabled={scorecardBusy || Boolean(current)}
                      >
                        <ClipboardList className="size-3.5" />
                        Scorecard for this rule
                      </Button>
                    </div>
                  )}
                  {shown.mode !== "portfolio" && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-graphite"
                      onClick={() => navigate("/scan", { state: { params: shown } })}
                    >
                      <ScanLine className="size-3.5" />
                      Scan an index with this set-up
                    </Button>
                  )}
                  <Button variant="ghost" size="sm" onClick={handleCopyLink} className="text-graphite">
                    {copied ? <Check className="size-3.5 text-gain" /> : <Link2 className="size-3.5" />}
                    {copied ? "Link copied" : "Copy link to this set-up"}
                  </Button>
                  </div>
                </div>

                {keptView === "compare" ? (
                  <RuleComparison
                    kept={keptCard}
                    current={current}
                    words={{ a: ruleInWords(keptCard.cfg), b: ruleInWords(current.cfg) }}
                    onRemoveKept={handleRemoveKept}
                  />
                ) : (
                  offerScorecard &&
                  scorecard && (
                    <>
                      {keptView === "mismatch" && (
                        <KeptMismatch text={mismatchText(keptDiffs)} onRemoveKept={handleRemoveKept} />
                      )}
                      <RuleScorecard
                        state={scorecard}
                        onRetry={handleScorecard}
                        onOpenResults={() => setTab("results")}
                        scanTo={{ pathname: "/scan", state: { params: shown } }}
                        onKeep={keptCard ? undefined : handleKeep}
                        kept={keptView === "self"}
                        onRemoveKept={handleRemoveKept}
                      />
                    </>
                  )
                )}

                {/* Results / Validation switcher. A basket goes to
                    /api/portfolio/validate: the grid is scored on the book and
                    every leg is re-timed on its own. */}
                <Tabs value={tab} onValueChange={handleTab}>
                  <div className="flex items-center justify-between gap-3 border-b border-border">
                    <TabsList className="bg-transparent p-0 h-auto gap-1 rounded-none">
                      <TabsTrigger
                        value="results"
                        className="rounded-none border-b-2 border-transparent data-[state=active]:border-pencil data-[state=active]:shadow-none data-[state=active]:bg-transparent px-4 py-2 -mb-px text-sm"
                      >
                        Results
                      </TabsTrigger>
                      <TabsTrigger
                        value="validation"
                        disabled={validating}
                        className="rounded-none border-b-2 border-transparent data-[state=active]:border-pencil data-[state=active]:shadow-none data-[state=active]:bg-transparent px-4 py-2 -mb-px text-sm"
                      >
                        Validation
                        {!validation && !validating && (
                          <span className="ml-2 font-mono text-2xs text-pencil">run</span>
                        )}
                      </TabsTrigger>
                    </TabsList>
                    {tab === "validation" && validation && (
                      <Button variant="ghost" size="sm" onClick={handleValidate} disabled={validating} className="text-graphite">
                        Re-run checks
                      </Button>
                    )}
                  </div>
                </Tabs>

                {tab === "results" && (
                  <Stagger className="flex flex-col gap-5">
                    {/* First screen: the four numbers and the curve. Everything
                        else — seven more metrics, five more views — is one
                        click down, remembered. */}
                    <StaggerItem>
                      <HeadlineMetrics metrics={result.metrics} confidenceIntervals={result.confidence_intervals} />
                    </StaggerItem>
                    {/* The Sharpe above and the benchmark curve below invite a
                        comparison the page could not previously support. This
                        is the p-value between them. */}
                    {/* Side by side on wide screens: each is a few short lines,
                        and stacked full-width they left half of every row
                        empty. */}
                    <div className="grid gap-5 2xl:grid-cols-2 2xl:[&_.sheet]:h-full">
                    {result.benchmark_test && (
                      <StaggerItem>
                        <BenchmarkTest
                          test={result.benchmark_test}
                          benchmarkLabel={resultIsPortfolio ? "holding the basket" : "holding it"}
                          headlineSharpe={result.metrics?.sharpe_ratio}
                        />
                      </StaggerItem>
                    )}
                    {/* The cost box in the config panel takes a number on
                        trust. This says how much that trust is worth — the
                        charge at which the Sharpe above reaches zero. Single
                        names and baskets both carry it; gated on presence so
                        a backend older than the block renders nothing. */}
                    {result.cost_sensitivity && (
                      <StaggerItem>
                        <CostSensitivity data={result.cost_sensitivity} />
                      </StaggerItem>
                    )}
                    </div>
                    {resultIsPortfolio && (
                      <StaggerItem>
                        <PortfolioLegs result={result} />
                      </StaggerItem>
                    )}
                    <StaggerItem><EquityCurveChart data={result.equity_curve} /></StaggerItem>

                    <StaggerItem>
                      <MoreToggle
                        open={showDetail}
                        onToggle={toggleDetail}
                        controls="results-detail"
                        show="Show all metrics and charts"
                        hide="Hide the detail"
                        hint="drawdown, year by year, month by month, rolling Sharpe, regimes, every trade"
                      />
                    </StaggerItem>

                    {showDetail && (
                      <div id="results-detail" className="flex flex-col gap-5">
                        <StaggerItem>
                          <MoreMetrics metrics={result.metrics} confidenceIntervals={result.confidence_intervals} />
                        </StaggerItem>
                        <StaggerItem><DrawdownChart data={result.drawdown} /></StaggerItem>
                        {result.annual_returns?.length > 0 && (
                          <StaggerItem><AnnualReturnsChart data={result.annual_returns} /></StaggerItem>
                        )}
                        {result.monthly_returns?.length > 0 && (
                          <StaggerItem><MonthlyHeatmap data={result.monthly_returns} /></StaggerItem>
                        )}
                        <StaggerItem><RollingSharpeChart data={result.rolling_sharpe} /></StaggerItem>
                        {result.regimes && (
                          <StaggerItem><RegimeTable regimes={result.regimes} /></StaggerItem>
                        )}
                        {result.trades?.length > 0 && (
                          <StaggerItem><TradesTable trades={result.trades} /></StaggerItem>
                        )}
                      </div>
                    )}

                    {/* The limits of the result, stated where the result is. */}
                    <StaggerItem className="grid lg:grid-cols-[minmax(0,14rem)_minmax(0,1fr)] gap-x-8 gap-y-3 border-t border-border pt-6">
                      <p className="margin-note">What this backtest cannot tell you.</p>
                      <ul className="text-sm text-graphite leading-relaxed flex flex-col gap-2.5 max-w-prose">
                        <li>
                          <strong className="text-foreground font-medium">Survivorship bias.</strong>{" "}
                          Price history only exists for companies that still trade. Testing on{" "}
                          {resultIsPortfolio ? result.tickers.join(", ") : shown.ticker} is testing on
                          survivors — the delisted and bankrupt names that would have dragged the same
                          strategy down are simply not in the data.
                          {resultIsPortfolio &&
                            " A hand-picked basket of names you already know did well is the sharpest form of this."}
                        </li>
                        <li>
                          <strong className="text-foreground font-medium">
                            {resultIsPortfolio ? "One basket, one period." : "One ticker, one period."}
                          </strong>{" "}
                          A single result is one draw from a distribution.{" "}
                          {resultIsPortfolio
                            ? "Run the Validation tab to see whether these parameters hold for the whole basket on data they were never fitted to, and which names carried it."
                            : "Run the Validation tab to see whether these parameters hold on data they were never fitted to."}
                        </li>
                        <li>
                          <strong className="text-foreground font-medium">Idealised fills.</strong>{" "}
                          Every trade executes at the close at a flat{" "}
                          {feature("cost-in-bps")
                            ? `${Number((shown.transaction_cost * 10000).toFixed(2))} bps`
                            : `${(shown.transaction_cost * 100).toFixed(2)}%`}{" "}
                          cost. Real slippage widens when
                          you are trading size or trading a fast market.
                        </li>
                      </ul>
                    </StaggerItem>

                    <StaggerItem className="flex items-center gap-2 flex-wrap border-t border-border pt-4">
                      <span className="eyebrow mr-2">Export</span>
                      <Button variant="outline" size="sm" onClick={() => exportEquityCurve(result, params)}>
                        <Download className="size-3.5" /> Equity curve CSV
                      </Button>
                      <Button
                        variant="outline" size="sm"
                        onClick={() => exportTrades(result, params)}
                        disabled={!result.trades?.length}
                      >
                        <Download className="size-3.5" /> Trades CSV
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => exportMetrics(result, params)}>
                        <Download className="size-3.5" /> Metrics CSV
                      </Button>
                    </StaggerItem>
                  </Stagger>
                )}

                {tab === "validation" &&
                  (validating ? (
                    <div className="flex flex-col items-center justify-center h-72 sheet" aria-busy="true">
                      <Spinner size={8} className="text-pencil mb-4" />
                      {jobStatus === "queued" ? (
                        <>
                          <p className="text-sm text-graphite" role="status">Waiting in line…</p>
                          <p className="text-xs text-faint mt-1">
                            Other validations are running; yours starts as soon as there is room
                          </p>
                        </>
                      ) : (
                        <>
                          <p className="text-sm text-graphite">Sweeping parameters and shuffling signals…</p>
                          <p className="text-xs text-faint mt-1">
                            This runs hundreds of backtests — a few seconds
                          </p>
                        </>
                      )}
                    </div>
                  ) : validation ? (
                    <>
                      {allowance && typeof validation.free_validations_remaining === "number" && (
                        <p className="text-xs text-graphite mb-3" data-testid="free-validation-used">
                          {allowance.remaining} of {allowance.limit} validations left this month.{" "}
                          <Link to="/limits" className="text-pencil hover:underline">About the limits</Link>
                        </p>
                      )}
                      <ValidationPanel data={validation} />
                    </>
                  ) : (
                    <div className="flex flex-col items-center justify-center h-72 border-2 border-dashed border-border rounded-lg text-graphite px-6 text-center">
                      <p className="font-display text-xl font-semibold text-foreground">Check for overfitting</p>
                      <p className="text-sm mt-1 max-w-sm leading-relaxed">
                        {isPortfolio
                          ? "Tests whether these parameters survive for the whole basket on data they were not tuned on, and whether any name's timing beats random entries."
                          : "Tests whether these parameters survive on data they were not tuned on, and whether the signal timing beats random entries."}
                      </p>
                      {wallInPanel && (
                        <p className="text-sm mt-3 max-w-md leading-relaxed text-foreground" data-testid="pro-wall-reason">
                          {error.message}
                        </p>
                      )}
                      {error?.action === "validate" && error.status === 402 ? (
                        <Button asChild className="mt-4">
                          <Link to="/limits">
                            {allowance
                              ? "This month's validations are used — see the limits"
                              : "Validation is switched off — see the limits"}
                          </Link>
                        </Button>
                      ) : (
                        <>
                          <Button onClick={handleValidate} className="mt-4">
                            Run validation
                          </Button>
                          {allowance && (
                            <p className="text-xs text-faint mt-2" data-testid="free-validation-left">
                              {allowance.remaining} of {allowance.limit} free{" "}
                              {allowance.limit === 1 ? "validation" : "validations"} left this month
                            </p>
                          )}
                        </>
                      )}
                    </div>
                  ))}
              </m.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
