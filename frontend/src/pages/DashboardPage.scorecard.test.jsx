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
import { REFERENCE } from "../test/scorecardFixture";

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
    expect(button).toBeEnabled();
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
