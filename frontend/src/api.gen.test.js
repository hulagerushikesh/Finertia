import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

// The real module initialises Firebase; the API layer only needs currentUser.
vi.mock("./firebase", () => ({ auth: { currentUser: null } }));

import * as gen from "./api.gen";
import * as api from "./api";

const sent = () => vi.fn((method, url, body) => Promise.resolve({ method, url, body }));

describe("the generated client", () => {
  it("fills the path, encoding it", async () => {
    const send = sent();
    await gen.updateRule(send, { rule_id: "a/b c", body: { name: "x" } });
    expect(send).toHaveBeenCalledWith("PATCH", "/api/v1/rules/a%2Fb%20c", { name: "x" });
  });

  it("leaves empty query values out and keeps the schema's order", async () => {
    const send = sent();
    await gen.adminRuns(send, { limit: 50, offset: 0, uid: "", ticker: undefined });
    expect(send).toHaveBeenCalledWith("GET", "/api/v1/admin/runs?limit=50&offset=0", undefined);
    await gen.adminRuns(send, { ticker: "AAPL", limit: 5 });
    expect(send).toHaveBeenLastCalledWith("GET", "/api/v1/admin/runs?limit=5&ticker=AAPL", undefined);
  });

  it("refuses an argument the operation does not take, before any request", async () => {
    const send = sent();
    await expect(gen.getHistory(send, { page: 2 })).rejects.toThrow('get_history: unknown argument "page"');
    expect(send).not.toHaveBeenCalled();
  });

  it("refuses a missing required body or path value", async () => {
    const send = sent();
    await expect(gen.runBacktest(send, {})).rejects.toThrow('run_backtest: "body" is required');
    await expect(gen.deleteRule(send, {})).rejects.toThrow('delete_rule: "rule_id" is required');
    expect(send).not.toHaveBeenCalled();
  });
});

describe("api.js on top of it", () => {
  let fetchMock;
  beforeEach(() => {
    fetchMock = vi.fn(() => Promise.resolve(new Response("{}", { status: 200 })));
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  const call = () => {
    const [url, init] = fetchMock.mock.calls.at(-1);
    return [init.method, new URL(url).pathname + new URL(url).search, init.body && JSON.parse(init.body)];
  };

  it.each([
    [() => api.runBacktest({ ticker: "AAPL" }), ["POST", "/api/v1/backtest", { ticker: "AAPL" }]],
    [() => api.getPlans(), ["GET", "/api/v1/plans", undefined]],
    [() => api.getUsage(), ["GET", "/api/v1/me/usage", undefined]],
    [() => api.exportMyData(), ["GET", "/api/v1/me/export", undefined]],
    [() => api.deleteMyAccount("me@x.com"), ["DELETE", "/api/v1/me", { confirm: "me@x.com" }]],
    [() => api.listRules(), ["GET", "/api/v1/rules", undefined]],
    [() => api.saveRule("RSI dip", { a: 1 }), ["POST", "/api/v1/rules", { name: "RSI dip", rule: { a: 1 } }]],
    [() => api.updateRule("r1", { name: "n" }), ["PATCH", "/api/v1/rules/r1", { name: "n" }]],
    [() => api.deleteRule("r1"), ["DELETE", "/api/v1/rules/r1", undefined]],
    [() => api.listWatchlists(), ["GET", "/api/v1/watchlists", undefined]],
    [() => api.saveWatchlist("Banks", ["SBIN.NS"]), ["POST", "/api/v1/watchlists", { name: "Banks", tickers: ["SBIN.NS"] }]],
    [() => api.updateWatchlist("w1", { tickers: ["A"] }), ["PATCH", "/api/v1/watchlists/w1", { tickers: ["A"] }]],
    [() => api.deleteWatchlist("w1"), ["DELETE", "/api/v1/watchlists/w1", undefined]],
    [() => api.listAlerts(), ["GET", "/api/v1/alerts", undefined]],
    [() => api.saveAlert("r1", "w1"), ["POST", "/api/v1/alerts", { rule_id: "r1", watchlist_id: "w1" }]],
    [() => api.setAlertActive("a1", false), ["PATCH", "/api/v1/alerts/a1", { active: false }]],
    [() => api.deleteAlert("a1"), ["DELETE", "/api/v1/alerts/a1", undefined]],
    [() => api.runPortfolio({ tickers: ["A"] }), ["POST", "/api/v1/portfolio", { tickers: ["A"] }]],
    [() => api.compareRuns(["a", "b"]), ["POST", "/api/v1/compare", { run_ids: ["a", "b"] }]],
    [() => api.getHistory(10, 20), ["GET", "/api/v1/history?limit=10&offset=20", undefined]],
    [() => api.getHistoryRun("run-1"), ["GET", "/api/v1/history/run-1", undefined]],
    [() => api.getAdminStats(), ["GET", "/api/v1/admin/stats", undefined]],
    [() => api.getAdminFunnel(), ["GET", "/api/v1/admin/funnel", undefined]],
    [() => api.getAdminUsers(), ["GET", "/api/v1/admin/users?limit=50&offset=0", undefined]],
    [() => api.getAdminUsers(5, 0, "a@b"), ["GET", "/api/v1/admin/users?limit=5&offset=0&search=a%40b", undefined]],
    [() => api.updateUser("u1", { plan: "free" }), ["PATCH", "/api/v1/admin/users/u1", { plan: "free" }]],
    [() => api.getAdminRuns(50, 0, { uid: "u1" }), ["GET", "/api/v1/admin/runs?limit=50&offset=0&uid=u1", undefined]],
  ])("%s", async (run, expected) => {
    await run();
    expect(call()).toEqual(expected);
  });
});

describe("validations run as jobs", () => {
  let replies;
  let fetchMock;
  beforeEach(() => {
    vi.useFakeTimers();
    fetchMock = vi.fn(() => Promise.resolve(new Response(JSON.stringify(replies.shift()), { status: 200 })));
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });
  const urls = () => fetchMock.mock.calls.map(([url, init]) => `${init.method} ${new URL(url).pathname}`);

  it("starts the job, asks after it until done, and resolves with the result", async () => {
    replies = [{ id: "j1", status: "queued" }, { id: "j1", status: "running" }, { id: "j1", status: "done", result: { ok: 1 } }];
    const heard = [];
    const p = api.validateStrategy({ ticker: "AAPL" }, (s) => heard.push(s));
    await vi.runAllTimersAsync();
    expect(await p).toEqual({ ok: 1 });
    expect(urls()).toEqual(["POST /api/v1/jobs/validate", "GET /api/v1/jobs/j1", "GET /api/v1/jobs/j1"]);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ ticker: "AAPL" });
    expect(heard).toEqual(["queued", "running", "done"]);
  });

  it("a scan is a job too, and sends its list only for a watchlist", async () => {
    replies = [{ id: "s1", status: "done", result: { rows: [] } }, { id: "s2", status: "done", result: {} }];
    expect(await api.runScan({ strategy: "macd" }, "sp500", "w1")).toEqual({ rows: [] });
    await api.runScan({ strategy: "macd" }, "watchlist", "w1");
    expect(urls()).toEqual(["POST /api/v1/jobs/scan", "POST /api/v1/jobs/scan"]);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ strategy: "macd", universe: "sp500" });
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ strategy: "macd", universe: "watchlist", watchlist_id: "w1" });
  });

  it("a job already done needs no asking; a failed one rejects with its reason", async () => {
    replies = [{ id: "j2", status: "done", result: { book: true } }];
    expect(await api.validatePortfolio({ tickers: ["A"] })).toEqual({ book: true });
    expect(urls()).toEqual(["POST /api/v1/jobs/portfolio-validate"]);

    replies = [{ id: "j3", status: "failed", error: "Not enough data.", error_status: 422 }];
    await expect(api.validateStrategy({ ticker: "X" })).rejects.toMatchObject({ message: "Not enough data.", status: 422 });
  });
});
