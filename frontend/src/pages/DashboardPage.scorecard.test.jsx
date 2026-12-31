/**
 * The workspace's "Scorecard for this rule" button (brief
 * 2026-12-30-rule-scorecard, group B): who gets it, what it sends, and where
 * the card it fills lives. The API is mocked; runScorecard is the wrapper over
 * POST /api/v1/jobs/scorecard (api.test.js checks the request itself).
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, within, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import demo from "../demoData.json";

const api = vi.hoisted(() => ({
  runBacktest: vi.fn(),
  validateStrategy: vi.fn(),
  runPortfolio: vi.fn(),
  validatePortfolio: vi.fn(),
  runScorecard: vi.fn(),
  resumeScorecard: vi.fn(),
  runScan: vi.fn(),
  getUsage: vi.fn(),
  listRules: vi.fn(() => Promise.resolve({ rules: [], max: 20 })),
}));
vi.mock("../api", () => api);

const showToast = vi.hoisted(() => vi.fn());
vi.mock("../hooks/useToast", () => ({ useToast: () => ({ showToast }) }));

const NoChart = vi.hoisted(() => ({ default: () => null }));
vi.mock("../components/EquityCurveChart", () => NoChart);
vi.mock("../components/DrawdownChart", () => NoChart);
vi.mock("../components/MonthlyHeatmap", () => NoChart);
vi.mock("../components/RollingSharpeChart", () => NoChart);
vi.mock("../components/AnnualReturnsChart", () => NoChart);
vi.mock("../firebase", () => ({ auth: {}, db: {} }));

import DashboardPage, { isIndianTicker } from "./DashboardPage";
import { AuthContext } from "../context/AuthContext";
import { DEFAULTS } from "../components/ConfigPanel";
import { clearWorkspace, saveWorkspace } from "../lib/workspaceStore";
import { REFERENCE, RSI_FAST, COURSE_CFG, RSI_FAST_CFG } from "../test/scorecardFixture";
import { courseLink } from "./learn/course";

const RELIANCE = { ...DEFAULTS, ticker: "RELIANCE.NS" };
const BUTTON = { name: "Scorecard for this rule" };

function renderPage({ uid = "u1", params = RELIANCE, entry } = {}) {
  const at = entry ?? (params ? { pathname: "/dashboard", state: { params } } : "/dashboard");
  return render(
    <AuthContext.Provider value={{ user: uid ? { uid } : null }}>
      <MemoryRouter initialEntries={[at]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <DashboardPage />
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

async function run(ticker = "RELIANCE.NS") {
  await userEvent.click(screen.getByRole("button", { name: `Run backtest on ${ticker}` }));
  await screen.findByRole("heading", { name: ticker });
}

/** A job the test finishes by hand, reporting queued then running. */
function heldJob({ id = "j1" } = {}) {
  const job = {};
  api.runScorecard.mockImplementation((cfg, onStatus, onStart) => {
    job.onStatus = onStatus;
    if (id) onStart?.({ id, status: "queued" });
    onStatus("queued");
    return new Promise((resolve, reject) => {
      job.finish = (r = REFERENCE) => resolve(r);
      job.fail = (e) => reject(e);
    });
  });
  return job;
}

beforeEach(() => {
  Object.values(api).forEach((f) => f.mockReset());
  api.listRules.mockResolvedValue({ rules: [], max: 20 });
  showToast.mockReset();
  clearWorkspace();
  api.runBacktest.mockImplementation((p) => Promise.resolve({ ...demo, ticker: p.ticker }));
  api.getUsage.mockResolvedValue({ plan: "free", validation: false, validations_used: 0,
    validations_limit: 0, validations_remaining: 0 });
});

describe("who gets the button (AC1, AC2, AC3)", () => {
  it("shows it beside Scan for a .NS stock, with its cost before clicking", async () => {
    renderPage();
    await run();
    const offer = screen.getByTestId("scorecard-offer");
    expect(within(offer).getByRole("button", BUTTON)).toBeEnabled();
    expect(within(offer).getByTestId("scorecard-cost-note")).toHaveTextContent("Uses 1 validation and 1 run.");
    // Beside "Scan an index with this set-up": the same column of actions.
    expect(offer.parentElement).toContainElement(screen.getByRole("button", { name: /Scan an index with this set-up/ }));
    expect(api.runScorecard).not.toHaveBeenCalled();
  });

  it("shows it for a .BO stock and for an own rule", async () => {
    renderPage({ params: { ...DEFAULTS, ticker: "TCS.BO", strategy: "rules" } });
    expect(screen.getByTestId("rule-builder")).toBeInTheDocument();
    await run("TCS.BO");
    expect(screen.getByRole("button", BUTTON)).toBeInTheDocument();
  });

  it("shows no button for a US stock", async () => {
    renderPage({ params: DEFAULTS });
    await run("AAPL");
    expect(screen.queryByRole("button", BUTTON)).toBeNull();
    expect(screen.queryByText("Uses 1 validation and 1 run.")).toBeNull();
  });

  it("shows no button for a portfolio result", async () => {
    api.runPortfolio.mockResolvedValue({ ...demo, tickers: ["RELIANCE.NS", "TCS.NS"], aligned_bars: 100, legs: [] });
    renderPage({ params: { ...DEFAULTS, mode: "portfolio", ticker: "RELIANCE.NS", tickers: ["RELIANCE.NS", "TCS.NS"] } });
    await userEvent.click(screen.getAllByRole("button", { name: "Run portfolio" })[0]);
    await screen.findByRole("heading", { name: "RELIANCE.NS · TCS.NS" });
    expect(screen.queryByRole("button", BUTTON)).toBeNull();
  });

  it("shows no button when signed out", async () => {
    renderPage({ uid: null });
    await run();
    expect(screen.queryByRole("button", BUTTON)).toBeNull();
  });

  it("isIndianTicker follows the .NS / .BO suffix", () => {
    expect(isIndianTicker("RELIANCE.NS")).toBe(true);
    expect(isIndianTicker("tcs.bo")).toBe(true);
    expect(isIndianTicker("AAPL")).toBe(false);
    expect(isIndianTicker("NSE.L")).toBe(false);
    expect(isIndianTicker(undefined)).toBe(false);
  });
});

describe("what one click sends (AC4)", () => {
  it("sends one scorecard job with the run on screen, even after the panel is edited", async () => {
    api.runScorecard.mockResolvedValue(REFERENCE);
    renderPage();
    await run();
    await userEvent.clear(screen.getByLabelText("Ticker"));
    await userEvent.type(screen.getByLabelText("Ticker"), "INFY.NS");
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByTestId("scorecard-holding");
    expect(api.runScorecard).toHaveBeenCalledOnce();
    expect(api.runScorecard.mock.calls[0][0]).toMatchObject({ ticker: "RELIANCE.NS" });
    expect(api.validateStrategy).not.toHaveBeenCalled();
    expect(api.runScan).not.toHaveBeenCalled();
  });
});

describe("while it runs (AC5)", () => {
  it("says it is waiting in line, then working; the button is disabled and a second click sends nothing", async () => {
    const job = heldJob();
    renderPage();
    await run();
    const button = screen.getByRole("button", BUTTON);
    await userEvent.click(button);
    expect(await screen.findByText(/Waiting in line/)).toBeInTheDocument();
    expect(button).toBeDisabled();
    await userEvent.click(button);
    job.onStatus("running");
    expect(await screen.findByText(/^Working/)).toBeInTheDocument();
    expect(api.runScorecard).toHaveBeenCalledOnce();
    job.finish();
    expect(await screen.findByTestId("scorecard-holding")).toBeInTheDocument();
    // A finished card for this run is on screen: pressing again would only charge for the same card.
    expect(button).toBeDisabled();
  });
});

describe("the card on the workspace (AC6, AC12)", () => {
  it("opens with every line, and the holding line goes back to the Results tab", async () => {
    api.runScorecard.mockResolvedValue(REFERENCE);
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    for (const id of ["scorecard-holding", "scorecard-validation", "scorecard-split", "scorecard-today", "scorecard-members", "scorecard-cost"]) {
      expect(await screen.findByTestId(id)).toBeInTheDocument();
    }
    expect(screen.getByTestId("scorecard-holding")).toHaveTextContent("₹3.04 lakh");
    await userEvent.click(within(screen.getByTestId("scorecard-holding")).getByRole("button"));
    expect(screen.getByRole("tab", { name: "Results" })).toHaveAttribute("aria-selected", "true");
    // Following the link costs nothing.
    expect(api.runScorecard).toHaveBeenCalledOnce();
    expect(api.validateStrategy).not.toHaveBeenCalled();
  });

  it("updates the validations left when the job took a free one", async () => {
    api.getUsage.mockResolvedValue({ plan: "free", validation: false, validations_used: 0,
      validations_limit: 10, validations_remaining: 10 });
    api.validateStrategy.mockRejectedValue(Object.assign(new Error("down"), { status: 503 }));
    api.runScorecard.mockResolvedValue({ ...REFERENCE, free_validations_remaining: 9 });
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByTestId("scorecard-holding");
    await userEvent.click(screen.getByRole("tab", { name: /Validation/ }));
    expect(await screen.findByTestId("free-validation-left")).toHaveTextContent("9 of 10 free validations left");
  });
});

describe("failures (edge cases)", () => {
  it("shows the server's message and retries on request", async () => {
    const outage = Object.assign(new Error("No stored prices for this index and range yet."), { status: 503 });
    api.runScorecard.mockRejectedValueOnce(outage).mockResolvedValueOnce(REFERENCE);
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    const card = await screen.findByTestId("rule-scorecard");
    expect(card).toHaveTextContent("No stored prices for this index and range yet.");
    await userEvent.click(within(card).getByRole("button", { name: "Try again" }));
    expect(await screen.findByTestId("scorecard-holding")).toBeInTheDocument();
    expect(api.runScorecard).toHaveBeenCalledTimes(2);
  });

  it("a 402 shows the allowance message and the limits", async () => {
    const limit = Object.assign(new Error("You have used your 10 validations for this month."), { status: 402 });
    api.runScorecard.mockRejectedValue(limit);
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    const card = await screen.findByTestId("rule-scorecard");
    expect(card).toHaveTextContent("You have used your 10 validations for this month.");
    expect(within(card).getByRole("link", { name: "See the limits" })).toHaveAttribute("href", "/limits");
  });

  it("an incomplete result is an error, never a half-filled card", async () => {
    api.runScorecard.mockResolvedValue({ ...REFERENCE, members: undefined });
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    const card = await screen.findByTestId("rule-scorecard");
    expect(card).toHaveTextContent(/came back incomplete/);
    expect(screen.queryByTestId("scorecard-holding")).toBeNull();
    expect(card.textContent).not.toMatch(/NaN|undefined/);
  });
});

describe("which run the card belongs to (AC11)", () => {
  it("a new backtest removes the card", async () => {
    api.runScorecard.mockResolvedValue(REFERENCE);
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByTestId("scorecard-holding");
    await userEvent.click(screen.getByRole("button", { name: "Run backtest on RELIANCE.NS" }));
    await screen.findByRole("heading", { name: "RELIANCE.NS" });
    await waitFor(() => expect(screen.queryByTestId("rule-scorecard")).toBeNull());
  });

  it("switching mode removes the card", async () => {
    api.runScorecard.mockResolvedValue(REFERENCE);
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByTestId("scorecard-holding");
    // The Universe toggle sits under Advanced.
    if (!screen.queryByRole("button", { name: "Portfolio" })) {
      await userEvent.click(screen.getByRole("button", { name: /Advanced/ }));
    }
    await userEvent.click(screen.getByRole("button", { name: "Portfolio" }));
    await waitFor(() => expect(screen.queryByTestId("rule-scorecard")).toBeNull());
  });

  it("leaving the page and coming back keeps the card, without asking again", async () => {
    api.runScorecard.mockResolvedValue(REFERENCE);
    const first = renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByTestId("scorecard-holding");
    first.unmount();

    renderPage({ params: null });
    expect(screen.getByTestId("scorecard-holding")).toHaveTextContent("₹3.04 lakh");
    expect(api.runScorecard).toHaveBeenCalledOnce();
  });

  it("a card that finishes after a newer run is not shown on it", async () => {
    const job = heldJob();
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByText(/Waiting in line/);
    await userEvent.click(screen.getByRole("button", { name: "Run backtest on RELIANCE.NS" }));
    await screen.findByRole("heading", { name: "RELIANCE.NS" });
    job.onStatus("running");
    job.finish();
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId("rule-scorecard")).toBeNull();
  });

  it("a card that finishes after the user left and ran something else is not kept", async () => {
    const job = heldJob();
    const first = renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    first.unmount();
    // Back, and a new run before the old job finishes.
    renderPage({ params: null });
    await userEvent.click(screen.getByRole("button", { name: "Run backtest on RELIANCE.NS" }));
    await screen.findByRole("heading", { name: "RELIANCE.NS" });
    job.finish();
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId("rule-scorecard")).toBeNull();
  });

  it("a workspace saved before the scorecard existed still loads", () => {
    saveWorkspace("u1", { params: RELIANCE, result: { ...demo, ticker: "RELIANCE.NS" }, ranParams: RELIANCE,
      validation: null, tab: "results" });
    renderPage({ params: null });
    expect(screen.getByRole("heading", { name: "RELIANCE.NS" })).toBeInTheDocument();
    expect(screen.getByRole("button", BUTTON)).toBeEnabled();
    expect(screen.queryByTestId("rule-scorecard")).toBeNull();
  });
});

describe("a scorecard still running when the user leaves (AC11, QA medium)", () => {
  /** The resumed poll of a job sent earlier, finished by hand. */
  function heldResume(status = "running") {
    const r = {};
    api.resumeScorecard.mockImplementation((id, onStatus) => {
      r.id = id;
      r.onStatus = onStatus;
      onStatus(status);
      return new Promise((resolve, reject) => {
        r.finish = (x = REFERENCE) => resolve(x);
        r.fail = (e) => reject(e);
      });
    });
    return r;
  }

  async function leaveWhileRunning() {
    const job = heldJob();
    const first = renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByText(/Waiting in line/);
    first.unmount();
    return job;
  }

  it("on return shows it working, the button disabled, and a click sends no second job", async () => {
    await leaveWhileRunning();
    const resumed = heldResume();
    renderPage({ params: null });
    expect(await screen.findByText(/^Working/)).toBeInTheDocument();
    const button = screen.getByRole("button", BUTTON);
    expect(button).toBeDisabled();
    await userEvent.click(button);
    expect(api.runScorecard).toHaveBeenCalledOnce();
    expect(api.resumeScorecard).toHaveBeenCalledOnce();
    expect(resumed.id).toBe("j1");
    resumed.finish();
    expect(await screen.findByTestId("scorecard-holding")).toHaveTextContent("₹3.04 lakh");
    expect(api.runScorecard).toHaveBeenCalledOnce();
  });

  it("the first job finishing after the return is not overwritten, and the card is kept for the next visit", async () => {
    const job = await leaveWhileRunning();
    const resumed = heldResume();
    const second = renderPage({ params: null });
    await screen.findByText(/^Working/);
    // The original poll (still running unmounted) finishes first.
    job.finish();
    await new Promise((r) => setTimeout(r, 20));
    resumed.finish();
    expect(await screen.findByTestId("scorecard-holding")).toBeInTheDocument();
    second.unmount();

    renderPage({ params: null });
    expect(screen.getByTestId("scorecard-holding")).toHaveTextContent("₹3.04 lakh");
    expect(api.runScorecard).toHaveBeenCalledOnce();
  });

  it("a job the server no longer has (404) goes back to the button, with no charge claim", async () => {
    await leaveWhileRunning();
    const resumed = heldResume();
    renderPage({ params: null });
    await screen.findByText(/^Working/);
    resumed.fail(Object.assign(new Error("No such job."), { status: 404 }));
    await waitFor(() => expect(screen.queryByTestId("rule-scorecard")).toBeNull());
    expect(screen.getByRole("button", BUTTON)).toBeEnabled();
    expect(screen.queryByText(/Nothing is taken from your allowance/)).toBeNull();
    expect(api.runScorecard).toHaveBeenCalledOnce();
  });

  it("with no job id known (left before the server answered), it goes back to the button", async () => {
    heldJob({ id: null });
    const first = renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    first.unmount();
    renderPage({ params: null });
    expect(screen.queryByTestId("rule-scorecard")).toBeNull();
    expect(screen.getByRole("button", BUTTON)).toBeEnabled();
    expect(api.resumeScorecard).not.toHaveBeenCalled();
  });

  it("a resumed job that finishes after a newer run is not shown on it", async () => {
    await leaveWhileRunning();
    const resumed = heldResume();
    renderPage({ params: null });
    await screen.findByText(/^Working/);
    await userEvent.click(screen.getByRole("button", { name: "Run backtest on RELIANCE.NS" }));
    await screen.findByRole("heading", { name: "RELIANCE.NS" });
    await waitFor(() => expect(screen.queryByTestId("rule-scorecard")).toBeNull());
    resumed.finish();
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId("rule-scorecard")).toBeNull();
  });
});

describe("a 'done' status heard before the result (QA info)", () => {
  it("keeps the working state until the result itself arrives", async () => {
    const job = heldJob();
    renderPage();
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByText(/Waiting in line/);
    job.onStatus("done");
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.getByTestId("rule-scorecard")).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("button", BUTTON)).toBeDisabled();
    job.finish();
    expect(await screen.findByTestId("scorecard-holding")).toBeInTheDocument();
  });
});

/* ---- Compare two rules (brief 2026-12-31-compare-two-rules) ---- */

const SMA = { ...DEFAULTS, ...COURSE_CFG };
const RSI = { ...DEFAULTS, ...RSI_FAST_CFG };
const KEEP = { name: "Keep to compare" };
const REMOVE = { name: "Remove kept card" };

/** The scorecard job answers with the card of the rule it was sent, a new
 * object each time as a parsed response is. */
function answerByRule() {
  api.runScorecard.mockImplementation((cfg) =>
    Promise.resolve(structuredClone(JSON.stringify(cfg.rule) === JSON.stringify(SMA.rule) ? REFERENCE : RSI_FAST)),
  );
}

/** Run, press Scorecard and wait for the finished card. */
async function scorecardFor(ticker = "RELIANCE.NS") {
  await run(ticker);
  await userEvent.click(screen.getByRole("button", BUTTON));
  await screen.findByTestId(/^(scorecard|comparison)-holding$/);
}

/** Keep the 200-day card, then leave the page. */
async function keepTheSmaCard() {
  answerByRule();
  const first = renderPage({ params: SMA });
  await scorecardFor();
  await userEvent.click(screen.getByRole("button", KEEP));
  first.unmount();
}

describe("keeping a card (AC1, AC2, AC3)", () => {
  it("a finished card offers Keep; keeping sends nothing and shows the card once, marked kept", async () => {
    answerByRule();
    renderPage({ params: SMA });
    await run();
    expect(screen.queryByRole("button", KEEP)).toBeNull();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByTestId("scorecard-holding");
    const usage = api.getUsage.mock.calls.length;
    await userEvent.click(screen.getByRole("button", KEEP));
    expect(screen.getAllByTestId("rule-scorecard")).toHaveLength(1);
    expect(screen.queryByTestId("rule-comparison")).toBeNull();
    expect(screen.getByTestId("scorecard-kept")).toHaveTextContent("Kept to compare");
    expect(screen.getByRole("button", REMOVE)).toBeInTheDocument();
    // AC3: one kept at a time.
    expect(screen.queryByRole("button", KEEP)).toBeNull();
    expect(api.runScorecard).toHaveBeenCalledOnce();
    expect(api.getUsage.mock.calls.length).toBe(usage);
    expect(api.validateStrategy).not.toHaveBeenCalled();
  });

  it("after removal, a finished card offers Keep again", async () => {
    answerByRule();
    renderPage({ params: SMA });
    await scorecardFor();
    await userEvent.click(screen.getByRole("button", KEEP));
    await userEvent.click(screen.getByRole("button", REMOVE));
    expect(screen.getByRole("button", KEEP)).toBeInTheDocument();
    expect(screen.getByTestId("scorecard-holding")).toHaveTextContent("₹3.04 lakh");
    expect(api.runScorecard).toHaveBeenCalledOnce();
  });
});

describe("the comparison on the workspace (AC14, AC26, AC28)", () => {
  it("keep the 200-day card, run the 2-day RSI rule, press Scorecard: both show, for two scorecard jobs in all", async () => {
    await keepTheSmaCard();
    renderPage({ params: RSI });
    await scorecardFor();
    const view = await screen.findByTestId("rule-comparison");
    expect(screen.queryByTestId("rule-scorecard")).toBeNull();
    expect(within(view).getByTestId("comparison-holding-a")).toHaveTextContent("₹3.04 lakh with the rule over 74 trades");
    expect(within(view).getByTestId("comparison-holding-b")).toHaveTextContent("₹0.94 lakh with the rule over 221 trades");
    expect(within(view).getByTestId("comparison-holding-a")).toHaveTextContent("₹6.35 lakh");
    expect(within(view).getByTestId("comparison-holding-b")).toHaveTextContent("₹6.35 lakh");
    expect(within(view).getByTestId("comparison-cost-a")).toHaveTextContent("12.4× headroom");
    expect(within(view).getByTestId("comparison-cost-b")).toHaveTextContent("0.8× headroom");
    expect(within(view).getByTestId("comparison-head-a")).toHaveTextContent("Price is above SMA (200 days)");
    expect(within(view).getByTestId("comparison-head-b")).toHaveTextContent("RSI (2 days) is below 10");
    expect(screen.queryByTestId("kept-card-line")).toBeNull();
    expect(api.runScorecard).toHaveBeenCalledTimes(2);
    expect(api.validateStrategy).not.toHaveBeenCalled();
    expect(api.runScan).not.toHaveBeenCalled();
    expect(api.resumeScorecard).not.toHaveBeenCalled();
  });

  it("the same rule kept and run again gives two identical columns", async () => {
    await keepTheSmaCard();
    renderPage({ params: SMA });
    await scorecardFor();
    await screen.findByTestId("rule-comparison");
    expect(screen.getByTestId("comparison-holding-a").textContent.replace("Kept rule", ""))
      .toBe(screen.getByTestId("comparison-holding-b").textContent.replace("This run's rule", ""));
  });
});

describe("how long the kept card lasts (AC6, AC7)", () => {
  it("survives editing the rule and a new backtest, which still removes the current card", async () => {
    answerByRule();
    renderPage({ params: SMA });
    await scorecardFor();
    await userEvent.click(screen.getByRole("button", KEEP));
    const days = screen.getAllByLabelText("Entry condition 1 right: days")[0];
    await userEvent.clear(days);
    await userEvent.type(days, "100");
    expect(screen.getByTestId("scorecard-kept")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Run backtest on RELIANCE.NS" }));
    await waitFor(() => expect(screen.queryByTestId("rule-scorecard")).toBeNull());
    expect(screen.getByTestId("kept-card-line")).toHaveTextContent("Price is above SMA (200 days)");
    await userEvent.click(screen.getByRole("button", BUTTON));
    const view = await screen.findByTestId("rule-comparison");
    expect(within(view).getByTestId("comparison-head-b")).toHaveTextContent("Price is above SMA (100 days)");
  });

  it("survives switching to portfolio mode and back, with its one line", async () => {
    answerByRule();
    renderPage({ params: SMA });
    await scorecardFor();
    await userEvent.click(screen.getByRole("button", KEEP));
    if (!screen.queryByRole("button", { name: "Portfolio" })) {
      await userEvent.click(screen.getByRole("button", { name: /Advanced/ }));
    }
    await userEvent.click(screen.getByRole("button", { name: "Portfolio" }));
    expect(await screen.findByTestId("kept-card-line")).toHaveTextContent("RELIANCE.NS");
    await userEvent.click(screen.getByRole("button", { name: "One ticker" }));
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
  });

  it("survives leaving the page and coming back, shown as the kept card", async () => {
    await keepTheSmaCard();
    renderPage({ params: null });
    expect(screen.getByTestId("scorecard-kept")).toBeInTheDocument();
    expect(screen.getAllByTestId("rule-scorecard")).toHaveLength(1);
  });

  it("survives a History re-run (location.state.params)", async () => {
    await keepTheSmaCard();
    renderPage({ params: RSI });
    expect(screen.getByTestId("kept-card-line")).toHaveTextContent("Price is above SMA (200 days)");
  });

  it("survives arriving by a course link (URL parameters)", async () => {
    await keepTheSmaCard();
    renderPage({ entry: courseLink("dashboard", "rsi_fast") });
    // The run left on screen is still the kept one until Run is pressed.
    expect(screen.getByTestId("scorecard-kept")).toBeInTheDocument();
    await run();
    expect(screen.getByTestId("kept-card-line")).toHaveTextContent("Kept to compare: RELIANCE.NS");
    await userEvent.click(screen.getByRole("button", BUTTON));
    expect(await screen.findByTestId("comparison-head-b")).toHaveTextContent("RSI (2 days)");
  });
});

describe("memory only (AC8)", () => {
  it("writes nothing to localStorage or sessionStorage and nothing to the server", async () => {
    localStorage.clear();
    sessionStorage.clear();
    await keepTheSmaCard();
    const stored = [localStorage, sessionStorage].flatMap((s) => Object.keys(s).map((k) => s.getItem(k))).join(" ");
    expect(stored).not.toMatch(/beats_holding|holding_total_return|RELIANCE/);
    expect(api.runScorecard).toHaveBeenCalledOnce();
  });

  it("is gone after sign-out (clearWorkspace) and for another account", async () => {
    await keepTheSmaCard();
    const other = renderPage({ uid: "u2", params: RSI });
    expect(screen.queryByTestId("kept-card-line")).toBeNull();
    other.unmount();
    clearWorkspace();
    renderPage({ params: RSI });
    expect(screen.queryByTestId("kept-card-line")).toBeNull();
  });

  it("goes when the signed-in account changes while the page is open", async () => {
    await keepTheSmaCard();
    const view = renderPage({ params: RSI });
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
    view.rerender(
      <AuthContext.Provider value={{ user: null }}>
        <MemoryRouter initialEntries={[{ pathname: "/dashboard", state: { params: RSI } }]}>
          <DashboardPage />
        </MemoryRouter>
      </AuthContext.Provider>,
    );
    await waitFor(() => expect(screen.queryByTestId("kept-card-line")).toBeNull());
  });
});

describe("the kept line on any result (AC4, AC5)", () => {
  it("shows on a US result", async () => {
    await keepTheSmaCard();
    renderPage({ params: DEFAULTS });
    await run("AAPL");
    expect(screen.getByTestId("kept-card-line")).toHaveTextContent("RELIANCE.NS");
  });

  it("shows on a portfolio result", async () => {
    await keepTheSmaCard();
    api.runPortfolio.mockResolvedValue({ ...demo, tickers: ["RELIANCE.NS", "TCS.NS"], aligned_bars: 100, legs: [] });
    renderPage({ params: { ...DEFAULTS, mode: "portfolio", tickers: ["RELIANCE.NS", "TCS.NS"] } });
    await userEvent.click(screen.getAllByRole("button", { name: "Run portfolio" })[0]);
    await screen.findByRole("heading", { name: "RELIANCE.NS · TCS.NS" });
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
  });

  it("Remove kept card from the line sends nothing", async () => {
    await keepTheSmaCard();
    renderPage({ params: RSI });
    await run();
    await userEvent.click(within(screen.getByTestId("kept-card-line")).getByRole("button", REMOVE));
    expect(screen.queryByTestId("kept-card-line")).toBeNull();
    expect(api.runScorecard).toHaveBeenCalledOnce();
  });

  it("Remove kept card from the comparison leaves the current card as it is", async () => {
    await keepTheSmaCard();
    renderPage({ params: RSI });
    await scorecardFor();
    await screen.findByTestId("rule-comparison");
    await userEvent.click(screen.getByRole("button", REMOVE));
    expect(screen.queryByTestId("rule-comparison")).toBeNull();
    expect(screen.getByTestId("scorecard-holding")).toHaveTextContent("₹0.94 lakh");
    expect(screen.getByRole("button", KEEP)).toBeInTheDocument();
    expect(api.runScorecard).toHaveBeenCalledTimes(2);
  });
});

describe("a different set-up (AC12, AC13)", () => {
  it("shows the current card alone under a message naming the difference, then compares a matching card", async () => {
    await keepTheSmaCard();
    const other = renderPage({ params: { ...RSI, ticker: "TCS.NS" } });
    await scorecardFor("TCS.NS");
    expect(screen.getByTestId("kept-mismatch")).toHaveTextContent(
      "No comparison: the stock differs (kept RELIANCE.NS, this card TCS.NS). The kept card is still kept.",
    );
    expect(screen.queryByTestId("rule-comparison")).toBeNull();
    expect(screen.getAllByTestId("rule-scorecard")).toHaveLength(1);
    expect(screen.queryByTestId("kept-card-line")).toBeNull();
    expect(screen.queryByRole("button", KEEP)).toBeNull();
    other.unmount();

    renderPage({ params: RSI });
    await scorecardFor();
    expect(await screen.findByTestId("rule-comparison")).toBeInTheDocument();
    expect(screen.getByTestId("comparison-head-a")).toHaveTextContent("SMA (200 days)");
  });

  it("names two differences, and Remove kept card from the message keeps the current card", async () => {
    await keepTheSmaCard();
    renderPage({ params: { ...RSI, start: "2016-01-01", stop_loss: 0.05 } });
    await scorecardFor();
    const msg = screen.getByTestId("kept-mismatch");
    expect(msg).toHaveTextContent("the start date differs (kept 2015-01-01, this card 2016-01-01)");
    expect(msg).toHaveTextContent("the stop-loss differs (kept off, this card 5%)");
    expect(msg.textContent).not.toMatch(/start:|stop_loss|cost_model/);
    await userEvent.click(within(msg).getByRole("button", REMOVE));
    expect(screen.queryByTestId("kept-mismatch")).toBeNull();
    expect(screen.getByTestId("scorecard-holding")).toBeInTheDocument();
    expect(api.runScorecard).toHaveBeenCalledTimes(2);
  });
});

describe("while rule B is made (AC23, AC24, AC25)", () => {
  it("keeps the kept card, shows the usual waiting text, and a second click sends nothing", async () => {
    await keepTheSmaCard();
    const job = heldJob();
    renderPage({ params: RSI });
    await run();
    const button = screen.getByRole("button", BUTTON);
    await userEvent.click(button);
    expect(await screen.findByText(/Waiting in line/)).toBeInTheDocument();
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
    expect(button).toBeDisabled();
    await userEvent.click(button);
    expect(api.runScorecard).toHaveBeenCalledTimes(2);
    job.finish(RSI_FAST);
    expect(await screen.findByTestId("rule-comparison")).toBeInTheDocument();
  });

  it("leaving during B and coming back resumes by job id, and the comparison appears when it finishes", async () => {
    await keepTheSmaCard();
    heldJob({ id: "j2" });
    const first = renderPage({ params: RSI });
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByText(/Waiting in line/);
    first.unmount();

    const resumed = {};
    api.resumeScorecard.mockImplementation((id, onStatus) => {
      resumed.id = id;
      onStatus("running");
      return new Promise((resolve) => {
        resumed.finish = () => resolve(RSI_FAST);
      });
    });
    renderPage({ params: null });
    expect(await screen.findByText(/^Working/)).toBeInTheDocument();
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
    resumed.finish();
    expect(await screen.findByTestId("rule-comparison")).toBeInTheDocument();
    expect(api.resumeScorecard).toHaveBeenCalledOnce();
    expect(resumed.id).toBe("j2");
    expect(api.runScorecard).toHaveBeenCalledTimes(2);
  });

  it("a failed B leaves the kept card; Try again compares against it", async () => {
    await keepTheSmaCard();
    api.runScorecard
      .mockRejectedValueOnce(Object.assign(new Error("No stored prices for this index and range yet."), { status: 503 }))
      .mockResolvedValueOnce(RSI_FAST);
    renderPage({ params: RSI });
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    const card = await screen.findByRole("alert");
    expect(card).toHaveTextContent("No stored prices");
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
    await userEvent.click(within(card).getByRole("button", { name: "Try again" }));
    expect(await screen.findByTestId("rule-comparison")).toBeInTheDocument();
    expect(screen.getByTestId("comparison-head-a")).toHaveTextContent("SMA (200 days)");
  });

  it("an incomplete B leaves the kept card", async () => {
    await keepTheSmaCard();
    api.runScorecard.mockResolvedValue({ ...RSI_FAST, members: undefined });
    renderPage({ params: RSI });
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    expect(await screen.findByText(/came back incomplete/)).toBeInTheDocument();
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
  });

  it("a B the server no longer has (404 on resume) goes back to the button, the kept card still kept", async () => {
    await keepTheSmaCard();
    heldJob({ id: "j2" });
    const first = renderPage({ params: RSI });
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    await screen.findByText(/Waiting in line/);
    first.unmount();
    api.resumeScorecard.mockRejectedValue(Object.assign(new Error("No such job."), { status: 404 }));
    renderPage({ params: null });
    await waitFor(() => expect(screen.queryByTestId("rule-scorecard")).toBeNull());
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
    expect(screen.getByRole("button", BUTTON)).toBeEnabled();
  });

  it("a 402 for B shows the allowance message; the kept card stays", async () => {
    await keepTheSmaCard();
    api.runScorecard.mockRejectedValue(Object.assign(new Error("You have used your 10 validations for this month."), { status: 402 }));
    renderPage({ params: RSI });
    await run();
    await userEvent.click(screen.getByRole("button", BUTTON));
    expect(await screen.findByText("You have used your 10 validations for this month.")).toBeInTheDocument();
    expect(screen.getByTestId("kept-card-line")).toBeInTheDocument();
  });
});
