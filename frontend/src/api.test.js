import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

// The real module initialises Firebase; the API layer only needs currentUser.
const authState = vi.hoisted(() => ({ currentUser: null }));
vi.mock("./firebase", () => ({ auth: authState }));

import { runBacktest, getHistory, getAdminUsers, deleteMyAccount } from "./api";

function reply(status, body, headers = {}) {
  return Promise.resolve(
    new Response(body === undefined ? "not json" : JSON.stringify(body), { status, headers })
  );
}

let fetchMock;
beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  authState.currentUser = null;
});
afterEach(() => vi.unstubAllGlobals());

describe("apiFetch error messages", () => {
  it("passes a string detail through", async () => {
    fetchMock.mockReturnValue(reply(402, { detail: "Validation is a Pro feature." }));
    await expect(runBacktest({})).rejects.toMatchObject({
      message: "Validation is a Pro feature.",
      status: 402,
    });
  });

  // A 422 detail is an array of {loc, msg}; it used to render as "[object Object]".
  it("turns a 422 array into readable lines, naming the field and dropping 'Value error,'", async () => {
    fetchMock.mockReturnValue(
      reply(422, {
        detail: [
          { loc: ["body"], msg: "Value error, Date range 2024-01-01 → 2024-01-06 is too short" },
          { loc: ["body", "ticker"], msg: "Field required" },
        ],
      })
    );
    const err = await runBacktest({}).catch((e) => e);
    expect(err.message).toBe("Date range 2024-01-01 → 2024-01-06 is too short\nticker: Field required");
    expect(err.message).not.toContain("[object Object]");
  });

  it("falls back to the status when the body is not JSON", async () => {
    fetchMock.mockReturnValue(reply(500, undefined));
    await expect(runBacktest({})).rejects.toThrow("Unknown error");
  });

  it("falls back to HTTP <status> for an empty detail", async () => {
    fetchMock.mockReturnValue(reply(503, { detail: [] }));
    await expect(runBacktest({})).rejects.toThrow("HTTP 503");
  });

  it("carries the request id and Retry-After for the UI", async () => {
    fetchMock.mockReturnValue(
      reply(429, { detail: "Slow down" }, { "Retry-After": "12", "X-Request-Id": "req-abc" })
    );
    const err = await runBacktest({}).catch((e) => e);
    expect(err.retryAfter).toBe(12);
    expect(err.requestId).toBe("req-abc");
  });

  it("explains an unreachable API instead of 'Failed to fetch'", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(runBacktest({})).rejects.toThrow(/Cannot reach the API/);
  });
});

describe("apiFetch requests", () => {
  it("sends the Firebase ID token when signed in", async () => {
    authState.currentUser = { getIdToken: () => Promise.resolve("tok-123") };
    fetchMock.mockReturnValue(reply(200, { ok: true }));
    await runBacktest({ ticker: "AAPL" });
    const [, init] = fetchMock.mock.calls[0];
    expect(init.headers.Authorization).toBe("Bearer tok-123");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ ticker: "AAPL" });
  });

  it("sends no Authorization header when signed out", async () => {
    fetchMock.mockReturnValue(reply(200, []));
    await getHistory();
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBeUndefined();
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/history\?limit=20&offset=0$/);
  });

  it("encodes the admin search term", async () => {
    fetchMock.mockReturnValue(reply(200, {}));
    await getAdminUsers(50, 0, "a+b@x.com");
    expect(fetchMock.mock.calls[0][0]).toContain("search=a%2Bb%40x.com");
  });

  it("sends the typed confirmation with an account deletion", async () => {
    fetchMock.mockReturnValue(reply(200, { deleted: true }));
    await deleteMyAccount("me@x.com");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/api\/v1\/me$/);
    expect(init.method).toBe("DELETE");
    expect(JSON.parse(init.body)).toEqual({ confirm: "me@x.com" });
  });
});

describe("apiBase", () => {
  it("pins the production site to its own origin, whatever the build was given", async () => {
    const { apiBase } = await import("./api");
    const prod = { hostname: "finertia.hulage.in", origin: "https://finertia.hulage.in" };
    expect(apiBase("https://finertia-api-staging-818037622374.us-central1.run.app", prod)).toBe("https://finertia.hulage.in");
    expect(apiBase(undefined, prod)).toBe("https://finertia.hulage.in");
  });

  it("lets preview builds and local development use the configured base", async () => {
    const { apiBase } = await import("./api");
    const preview = { hostname: "finertia-abc-hulagerushikeshs-projects.vercel.app", origin: "https://x" };
    expect(apiBase("https://staging.example", preview)).toBe("https://staging.example");
    expect(apiBase(undefined, { hostname: "localhost", origin: "http://localhost:5174" })).toBe("http://localhost:8000");
  });
});

// The rule's scorecard (brief 2026-12-30-rule-scorecard): one job, polled
// like a validation.
describe("runScorecard", () => {
  it("sends one POST to /api/v1/jobs/scorecard with the params, then polls the job", async () => {
    vi.useFakeTimers();
    try {
      const { runScorecard } = await import("./api");
      fetchMock
        .mockReturnValueOnce(reply(202, { id: "j1", kind: "scorecard", status: "queued" }))
        .mockReturnValueOnce(reply(200, { id: "j1", kind: "scorecard", status: "running" }))
        .mockReturnValueOnce(reply(200, { id: "j1", kind: "scorecard", status: "done", result: { ticker: "RELIANCE.NS" } }));
      const statuses = [];
      const done = runScorecard({ ticker: "RELIANCE.NS", mode: "single" }, (s) => statuses.push(s));
      await vi.runAllTimersAsync();
      await expect(done).resolves.toEqual({ ticker: "RELIANCE.NS" });

      const urls = fetchMock.mock.calls.map(([url, init]) => `${init.method} ${new URL(url).pathname}`);
      expect(urls).toEqual(["POST /api/v1/jobs/scorecard", "GET /api/v1/jobs/j1", "GET /api/v1/jobs/j1"]);
      expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ ticker: "RELIANCE.NS", mode: "single" });
      expect(urls.some((u) => /jobs\/(validate|scan)/.test(u))).toBe(false);
      expect(statuses).toEqual(["queued", "running", "done"]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("hands the started job to onStart, so a caller can resume it by id", async () => {
    const { runScorecard } = await import("./api");
    fetchMock.mockReturnValueOnce(reply(202, { id: "j9", kind: "scorecard", status: "done", result: { ticker: "X.NS" } }));
    const started = [];
    await expect(runScorecard({ ticker: "X.NS" }, undefined, (job) => started.push(job.id))).resolves.toEqual({ ticker: "X.NS" });
    expect(started).toEqual(["j9"]);
  });

  it("resumeScorecard polls the job by id and sends no new job", async () => {
    vi.useFakeTimers();
    try {
      const { resumeScorecard } = await import("./api");
      fetchMock
        .mockReturnValueOnce(reply(200, { id: "j1", kind: "scorecard", status: "running" }))
        .mockReturnValueOnce(reply(200, { id: "j1", kind: "scorecard", status: "done", result: { ticker: "RELIANCE.NS" } }));
      const statuses = [];
      const done = resumeScorecard("j1", (s) => statuses.push(s));
      await vi.runAllTimersAsync();
      await expect(done).resolves.toEqual({ ticker: "RELIANCE.NS" });
      const urls = fetchMock.mock.calls.map(([url, init]) => `${init.method} ${new URL(url).pathname}`);
      expect(urls).toEqual(["GET /api/v1/jobs/j1", "GET /api/v1/jobs/j1"]);
      expect(statuses).toEqual(["running", "done"]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("resumeScorecard rejects with 404 for a job the server no longer has", async () => {
    const { resumeScorecard } = await import("./api");
    fetchMock.mockReturnValueOnce(reply(404, { detail: "No such job." }));
    await expect(resumeScorecard("gone")).rejects.toMatchObject({ status: 404 });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("rejects with the job's message and status when it fails while running", async () => {
    const { runScorecard } = await import("./api");
    fetchMock.mockReturnValueOnce(
      reply(202, { id: "j2", status: "failed", error: "No stored prices for this index and range yet.", error_status: 503 }),
    );
    await expect(runScorecard({ ticker: "RELIANCE.NS" })).rejects.toMatchObject({
      message: "No stored prices for this index and range yet.",
      status: 503,
    });
  });

  it("passes a refusal at submit through, as for validation", async () => {
    const { runScorecard } = await import("./api");
    fetchMock.mockReturnValueOnce(
      reply(400, { detail: "The scorecard is for Indian stocks only (symbols ending .NS or .BO)." }),
    );
    await expect(runScorecard({ ticker: "AAPL" })).rejects.toMatchObject({ status: 400 });
    expect(fetchMock).toHaveBeenCalledOnce();
  });
});
