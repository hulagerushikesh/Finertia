import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Routes, Route, useLocation } from "react-router-dom";

const api = vi.hoisted(() => ({
  runScan: vi.fn(), listRules: vi.fn(), listWatchlists: vi.fn(),
  saveWatchlist: vi.fn(), updateWatchlist: vi.fn(), deleteWatchlist: vi.fn(),
  listAlerts: vi.fn(), saveAlert: vi.fn(), setAlertActive: vi.fn(), deleteAlert: vi.fn(),
}));
vi.mock("../api", () => api);

import ScanPage, { scanSentence } from "./ScanPage";
import { DEFAULTS } from "../components/ConfigPanel";

const row = (ticker, sharpe, extra = {}) => ({
  ticker, status: "ok", total_return: 0.2, hold_total_return: 0.5, sharpe_ratio: sharpe,
  sharpe_vs_hold: -0.3, max_drawdown: -0.25, num_trades: 12, p_value: 0.6,
  beats_holding: false, survives_correction: false, ...extra,
});

const RESULT = {
  universe: "nasdaq100", universe_title: "Nasdaq-100", strategy: "momentum",
  summary: {
    stocks: 4, ran: 3, skipped: 1, made_money: 3, ahead_of_holding: 1,
    tested_against_holding: 3, beats_holding: 1, expected_by_chance: 0.15,
    survives_correction: 0, alpha: 0.05, median_sharpe: 0.4, median_excess_return: -0.3,
  },
  rows: [
    row("AAA", 0.2),
    row("BBB", 0.9, { sharpe_vs_hold: 0.5, p_value: 0.04, beats_holding: true }),
    row("CCC", 0.4),
    { ticker: "DDD", status: "skipped", reason: "DDD has no stored prices for this range yet" },
  ],
};

function Where() {
  const loc = useLocation();
  return <p data-testid="where">{loc.pathname} {loc.state?.params?.ticker} {loc.state?.params?.strategy}</p>;
}

const renderPage = (params = { ...DEFAULTS, strategy: "macd" }) =>
  render(
    <MemoryRouter initialEntries={[{ pathname: "/scan", state: { params } }]}>
      <Routes>
        <Route path="/scan" element={<ScanPage />} />
        <Route path="/dashboard" element={<Where />} />
      </Routes>
    </MemoryRouter>
  );

beforeEach(() => {
  api.runScan.mockReset();
  api.listRules.mockReset();
  api.listRules.mockResolvedValue({ rules: [], max: 20 });
  for (const f of ["listWatchlists", "saveWatchlist", "updateWatchlist", "deleteWatchlist"]) api[f].mockReset();
  api.listWatchlists.mockResolvedValue({ watchlists: [], max: 20, max_tickers: 50 });
  for (const f of ["listAlerts", "saveAlert", "setAlertActive", "deleteAlert"]) api[f].mockReset();
  api.listAlerts.mockResolvedValue({ alerts: [], max: 10, emails: false });
});

describe("ScanPage", () => {
  it("scans the workspace set-up on the chosen index", async () => {
    api.runScan.mockResolvedValue(RESULT);
    renderPage();
    expect(screen.getByText("MACD", { exact: false })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nasdaq-100" }));
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    expect(api.runScan).toHaveBeenCalledWith(expect.objectContaining({ strategy: "macd" }), "nasdaq100", null, expect.any(Function));
    expect(await screen.findByText(/Beat holding the stock on 1 of 3/)).toBeInTheDocument();
    expect(screen.getByText(/chance alone would give less than one/)).toBeInTheDocument();
    expect(screen.getByText(/Skipped: DDD/)).toBeInTheDocument();
  });

  it("sorts by Sharpe, best first, and flips on a second click", async () => {
    api.runScan.mockResolvedValue(RESULT);
    renderPage();
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    const order = () => screen.getAllByTestId("scan-row").map((r) => within(r).getAllByRole("cell")[0].textContent);
    expect(await screen.findAllByTestId("scan-row")).toHaveLength(3);
    expect(order()).toEqual(["BBB", "CCC", "AAA"]);
    await userEvent.click(screen.getByRole("button", { name: "Sort by Sharpe" }));
    expect(order()).toEqual(["AAA", "CCC", "BBB"]);
  });

  it("opens a stock in the workspace with the same set-up", async () => {
    api.runScan.mockResolvedValue(RESULT);
    renderPage();
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    await userEvent.click(await screen.findByRole("button", { name: "CCC" }));
    expect(screen.getByTestId("where")).toHaveTextContent("/dashboard CCC macd");
  });

  it("shows the server's refusal", async () => {
    api.runScan.mockRejectedValue(new Error("Too many requests. Try again in 20 second(s)."));
    renderPage();
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests");
  });
});

describe("ScanPage — a saved rule", () => {
  const RSI = {
    direction: "long",
    entry: { all: [{ left: { ind: "rsi", n: 14 }, op: "<", right: { value: 30 } }] },
    exit: { all: [{ left: { ind: "rsi", n: 14 }, op: ">", right: { value: 55 } }] },
  };

  it("scans a saved rule with the workspace's dates and costs", async () => {
    api.listRules.mockResolvedValue({ rules: [{ id: "r1", name: "RSI dip", rule: RSI }], max: 20 });
    api.runScan.mockResolvedValue(RESULT);
    renderPage({ ...DEFAULTS, strategy: "macd", start: "2018-01-01", transaction_cost: 0.002 });
    await userEvent.selectOptions(await screen.findByLabelText("What to scan"), "r1");
    expect(screen.getByText("Your rule “RSI dip”")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    expect(api.runScan).toHaveBeenCalledWith(
      expect.objectContaining({ strategy: "rules", rule: RSI, start: "2018-01-01", transaction_cost: 0.002 }),
      "nifty50",
      null,
      expect.any(Function)
    );
  });

  it("opens a stock from a saved-rule scan with that rule", async () => {
    api.listRules.mockResolvedValue({ rules: [{ id: "r1", name: "RSI dip", rule: RSI }], max: 20 });
    api.runScan.mockResolvedValue(RESULT);
    renderPage();
    await userEvent.selectOptions(await screen.findByLabelText("What to scan"), "r1");
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    await userEvent.click(await screen.findByRole("button", { name: "AAA" }));
    expect(screen.getByTestId("where")).toHaveTextContent("/dashboard AAA rules");
  });

  it("offers no choice when there are no saved rules", async () => {
    renderPage();
    await screen.findByRole("button", { name: "Run scan" });
    expect(screen.queryByLabelText("What to scan")).toBeNull();
  });
});

describe("ScanPage — the S&P 500", () => {
  it("says it is waiting in line while the scan is queued", async () => {
    let finish;
    api.runScan.mockImplementation((p, u, l, onStatus) => {
      onStatus("queued");
      return new Promise((r) => (finish = () => { onStatus("running"); r(RESULT); }));
    });
    renderPage();
    await userEvent.click(screen.getByRole("button", { name: "S&P 500" }));
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    expect(await screen.findByText(/Waiting in line/)).toBeInTheDocument();
    expect(screen.queryByText(/up to half a minute/)).toBeNull();
    finish();
    expect(await screen.findByText(/Beat holding the stock on 1 of 3/)).toBeInTheDocument();
    expect(screen.queryByText(/Waiting in line/)).toBeNull();
  });

  it("offers the S&P 500 and says it takes longer", async () => {
    let finish;
    api.runScan.mockReturnValue(new Promise((r) => (finish = r)));
    renderPage();
    await userEvent.click(screen.getByRole("button", { name: "S&P 500" }));
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    expect(api.runScan).toHaveBeenCalledWith(expect.anything(), "sp500", null, expect.any(Function));
    expect(screen.getByRole("status")).toHaveTextContent("up to half a minute");
    finish(RESULT);
    expect(await screen.findByText(/Beat holding the stock on 1 of 3/)).toBeInTheDocument();
  });
});

describe("ScanPage — watchlists", () => {
  const BANKS = { id: "w1", name: "Banks", tickers: ["HDFCBANK.NS", "SBIN.NS"] };

  it("scans one of your lists, and says a chosen list speaks only for itself", async () => {
    api.listWatchlists.mockResolvedValue({ watchlists: [BANKS], max: 20, max_tickers: 50 });
    api.runScan.mockResolvedValue({ ...RESULT, universe: "watchlist", universe_title: "Banks" });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /Banks/ }));
    expect(screen.getByRole("button", { name: /Banks/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Nifty 50" })).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    expect(api.runScan).toHaveBeenCalledWith(expect.objectContaining({ strategy: "macd" }), "watchlist", "w1", expect.any(Function));
    expect(await screen.findByText(/You chose these stocks/)).toBeInTheDocument();
    // Back to an index: the list is no longer sent.
    await userEvent.click(screen.getByRole("button", { name: "Nasdaq-100" }));
    await userEvent.click(screen.getByRole("button", { name: "Run scan" }));
    expect(api.runScan).toHaveBeenLastCalledWith(expect.anything(), "nasdaq100", null, expect.any(Function));
  });

  it("makes a list, which is then picked", async () => {
    api.saveWatchlist.mockResolvedValue({ id: "w2", name: "Mine", tickers: ["AAPL", "RELIANCE.NS"] });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Make a list of your own stocks" }));
    await userEvent.type(screen.getByLabelText("Name"), "Mine");
    await userEvent.type(screen.getByLabelText(/Stocks, separated/), "aapl, reliance.ns aapl");
    expect(screen.getByText(/^2 of up to 50/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save list" }));
    expect(api.saveWatchlist).toHaveBeenCalledWith("Mine", ["AAPL", "RELIANCE.NS"]);
    expect(await screen.findByRole("button", { name: /Mine/ })).toHaveAttribute("aria-pressed", "true");
  });

  it("shows the server's reason when a ticker is not tracked", async () => {
    api.saveWatchlist.mockRejectedValue(new Error("tickers: Not in the tracked indexes: RELIANCE (did you mean RELIANCE.NS?)."));
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Make a list of your own stocks" }));
    await userEvent.type(screen.getByLabelText("Name"), "x");
    await userEvent.type(screen.getByLabelText(/Stocks, separated/), "RELIANCE");
    await userEvent.click(screen.getByRole("button", { name: "Save list" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("did you mean RELIANCE.NS?");
  });

  it("edits and deletes a list, asking twice before it deletes", async () => {
    api.listWatchlists.mockResolvedValue({ watchlists: [BANKS], max: 20, max_tickers: 50 });
    api.updateWatchlist.mockResolvedValue({ ...BANKS, tickers: ["SBIN.NS"] });
    api.deleteWatchlist.mockResolvedValue(undefined);
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /Banks/ }));
    await userEvent.click(screen.getByRole("button", { name: "Edit this list" }));
    const box = screen.getByLabelText(/Stocks, separated/);
    expect(box).toHaveValue("HDFCBANK.NS, SBIN.NS");
    await userEvent.clear(box);
    await userEvent.type(box, "sbin.ns");
    await userEvent.click(screen.getByRole("button", { name: "Save list" }));
    expect(api.updateWatchlist).toHaveBeenCalledWith("w1", { name: "Banks", tickers: ["SBIN.NS"] });
    expect(await screen.findByRole("button", { name: /Banks · 1/ })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Edit this list" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete list" }));
    expect(api.deleteWatchlist).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Delete it for good" }));
    expect(api.deleteWatchlist).toHaveBeenCalledWith("w1");
    await screen.findByRole("button", { name: "Make a list of your own stocks" });
    expect(screen.queryByRole("button", { name: /Banks/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Nifty 50" })).toHaveAttribute("aria-pressed", "true");
  });
});

describe("ScanPage — evening alerts", () => {
  const BANKS = { id: "w1", name: "Banks", tickers: ["HDFCBANK.NS", "SBIN.NS"] };
  const RULE = { id: "r1", name: "Breakout", rule: { direction: "long" } };
  const ALERT = {
    id: "a1", rule_id: "r1", watchlist_id: "w1", active: true, rule_name: "Breakout", watchlist_name: "Banks",
    lastRun: { date: "2026-11-27", events: [{ ticker: "SBIN.NS", kind: "entry" }, { ticker: "HDFCBANK.NS", kind: "exit" }], emailed: false },
  };
  beforeEach(() => {
    api.listRules.mockResolvedValue({ rules: [RULE], max: 20 });
    api.listWatchlists.mockResolvedValue({ watchlists: [BANKS], max: 20, max_tickers: 50 });
  });

  it("adds an alert for the chosen rule and list, and says plainly it is not advice", async () => {
    api.saveAlert.mockResolvedValue({ ...ALERT, lastRun: undefined });
    renderPage();
    const section = await screen.findByRole("region", { name: "Evening alerts" });
    expect(section).toHaveTextContent("It is not advice");
    expect(section).toHaveTextContent("Emails are switched off");
    expect(within(section).getByText(/choose a saved rule and one of your lists/)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("What to scan"), "r1");
    await userEvent.click(screen.getByRole("button", { name: /^Banks/ }));
    await userEvent.click(within(section).getByRole("button", { name: "Alert me on “Breakout” for “Banks”" }));
    expect(api.saveAlert).toHaveBeenCalledWith("r1", "w1");
    expect(await within(section).findByText(/Not checked yet/)).toBeInTheDocument();
    expect(within(section).getByText("You already have this alert.")).toBeInTheDocument();
  });

  it("shows the last evening's result, pauses, and deletes after asking twice", async () => {
    api.listAlerts.mockResolvedValue({ alerts: [ALERT], max: 10, emails: true });
    api.setAlertActive.mockResolvedValue({ ...ALERT, active: false });
    api.deleteAlert.mockResolvedValue(undefined);
    renderPage();
    const row = await screen.findByTestId("alert-row");
    expect(row).toHaveTextContent("Checked 27 Nov: entry met on SBIN.NS; exit met on HDFCBANK.NS.");
    expect(screen.getByRole("region", { name: "Evening alerts" })).toHaveTextContent("emailed to your account");
    await userEvent.click(within(row).getByRole("button", { name: "Pause" }));
    expect(api.setAlertActive).toHaveBeenCalledWith("a1", false);
    expect(await within(row).findByText("paused")).toBeInTheDocument();
    await userEvent.click(within(row).getByRole("button", { name: "Delete alert" }));
    expect(api.deleteAlert).not.toHaveBeenCalled();
    await userEvent.click(within(row).getByRole("button", { name: "Delete it for good" }));
    expect(api.deleteAlert).toHaveBeenCalledWith("a1");
    await expect.poll(() => screen.queryByTestId("alert-row")).toBeNull();
  });

  it("drops a list's alerts when the list is deleted", async () => {
    api.listAlerts.mockResolvedValue({ alerts: [ALERT], max: 10, emails: false });
    api.deleteWatchlist.mockResolvedValue(undefined);
    renderPage();
    await screen.findByTestId("alert-row");
    await userEvent.click(screen.getByRole("button", { name: /^Banks/ }));
    await userEvent.click(screen.getByRole("button", { name: "Edit this list" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete list" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete it for good" }));
    await expect.poll(() => screen.queryByTestId("alert-row")).toBeNull();
  });
});

describe("scanSentence", () => {
  it("says when something survives the correction", () => {
    const s = { ...RESULT.summary, tested_against_holding: 50, beats_holding: 6, expected_by_chance: 2.5, survives_correction: 2 };
    expect(scanSentence(s)).toBe(
      "Beat holding the stock on 6 of 50; chance alone would give about 2.5. 2 still stand after correcting for testing 50 stocks at once."
    );
  });
});

describe("ScanPage — how the stocks were chosen", () => {
  const TODAY = { ...RESULT, universe: "nifty50", universe_title: "Nifty 50", universe_as_of: "2026-11-27",
    membership: "todays_list", unpriced: [], end: "2026-01-01" };
  const PIT = {
    ...RESULT, universe: "nifty50_history", universe_title: "Nifty 50, members at the time",
    membership: "point_in_time", end: "2026-01-01",
    unpriced: [{ ticker: "HDFC.NS", name: "Housing Development Finance Corporation Ltd.", member_from: "2020-01-01", member_to: "2023-07-13" }],
    rows: [
      row("CCC.NS", 0.4, { member_from: "2020-01-01", member_to: "2021-03-31" }),
      row("CCC.NS", 0.6, { member_from: "2023-09-29", member_to: "2026-01-01" }),
    ],
  };

  it("warns that today's list flatters the past and offers the members at the time", async () => {
    api.runScan.mockResolvedValueOnce(TODAY).mockResolvedValueOnce(PIT);
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Run scan" }));
    const note = await screen.findByTestId("membership-note");
    expect(note).toHaveTextContent("today’s members");
    expect(note).toHaveTextContent("about 7 points a year");
    expect(within(note).getByRole("link", { name: "Read the paper" })).toHaveAttribute("href", "/writeup/paper");
    await userEvent.click(within(note).getByRole("button", { name: "Scan the members at the time instead." }));
    expect(screen.getByRole("button", { name: "Nifty 50, members at the time" })).toHaveAttribute("aria-pressed", "true");
    // The link runs the scan itself; no second press of Run scan.
    expect(api.runScan).toHaveBeenCalledTimes(2);
    expect(api.runScan).toHaveBeenLastCalledWith(expect.anything(), "nifty50_history", null, expect.any(Function));
    expect(await screen.findByText(/Each company is tested only while it was in the Nifty 50/)).toBeInTheDocument();
  });

  it("offers the Next 50's members at the time from today's Next 50, and none for a US list", async () => {
    const next = { ...TODAY, universe: "niftynext50", universe_title: "Nifty Next 50" };
    api.runScan.mockResolvedValueOnce(next).mockResolvedValueOnce({ ...next, universe: "nasdaq100", universe_title: "Nasdaq-100" });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Run scan" }));
    let note = await screen.findByTestId("membership-note");
    expect(note).toHaveTextContent("about 14 points a year for an equal-weight Nifty Next 50");
    await userEvent.click(within(note).getByRole("button", { name: "Scan the members at the time instead." }));
    expect(screen.getByRole("button", { name: "Nifty Next 50, members at the time" })).toHaveAttribute("aria-pressed", "true");
    expect(api.runScan).toHaveBeenCalledTimes(2);
    expect(api.runScan).toHaveBeenLastCalledWith(expect.anything(), "niftynext50_history", null, expect.any(Function));
    note = await screen.findByTestId("membership-note");
    expect(note).toHaveTextContent("S&P 500");
    expect(within(note).queryByRole("button")).toBeNull();
  });

  it("names the Next 50 in a Next 50 members-at-the-time note", async () => {
    api.runScan.mockResolvedValue({ ...PIT, universe: "niftynext50_history", universe_title: "Nifty Next 50, members at the time" });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Run scan" }));
    expect(await screen.findByTestId("membership-note")).toHaveTextContent("tested only while it was in the Nifty Next 50");
  });

  it("shows each membership spell as its own row and names the members it cannot price", async () => {
    api.runScan.mockResolvedValue(PIT);
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Run scan" }));
    const rows = await screen.findAllByTestId("scan-row");
    expect(rows).toHaveLength(2);
    expect(screen.getByText("member 2020–2021")).toBeInTheDocument();
    expect(screen.getByText("member 2023–end")).toBeInTheDocument();
    const note = screen.getByTestId("membership-note");
    expect(note).toHaveTextContent("tested only while it was in the Nifty 50");
    expect(note).toHaveTextContent("1 member from this period can no longer be priced");
    expect(note).toHaveTextContent("Housing Development Finance");
  });

  it("adds no note to a watchlist scan", async () => {
    api.runScan.mockResolvedValue({ ...RESULT, membership: "watchlist", unpriced: [] });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Run scan" }));
    await screen.findAllByTestId("scan-row");
    expect(screen.queryByTestId("membership-note")).toBeNull();
  });
});
