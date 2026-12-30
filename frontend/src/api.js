import { auth } from "./firebase";
// Every call goes through the client generated from the API's own schema
// (api.gen.js, see backend/api_contract.py). A route renamed or removed on the
// server drops its export there, and this file then fails to build. Named
// imports, not `import * as`: only a missing named import stops the build.
// Each is aliased `gen…` because several share a name with the export here.
import {
  adminFunnel as genAdminFunnel,
  adminPatchUser as genAdminPatchUser,
  adminRuns as genAdminRuns,
  adminStats as genAdminStats,
  adminUsers as genAdminUsers,
  compareRuns as genCompareRuns,
  deleteAlert as genDeleteAlert,
  deleteMyAccount as genDeleteMyAccount,
  deleteRule as genDeleteRule,
  deleteWatchlist as genDeleteWatchlist,
  exportMyData as genExportMyData,
  getHistory as genGetHistory,
  getJob as genGetJob,
  getRun as genGetRun,
  listAlerts as genListAlerts,
  listPlans as genListPlans,
  listRules as genListRules,
  listWatchlists as genListWatchlists,
  myUsage as genMyUsage,
  runBacktest as genRunBacktest,
  runPortfolio as genRunPortfolio,
  saveAlert as genSaveAlert,
  saveRule as genSaveRule,
  saveWatchlist as genSaveWatchlist,
  startPortfolioValidation as genStartPortfolioValidation,
  startScan as genStartScan,
  startScorecard as genStartScorecard,
  startValidation as genStartValidation,
  updateAlert as genUpdateAlert,
  updateRule as genUpdateRule,
  updateWatchlist as genUpdateWatchlist,
} from "./api.gen";

// The production site always calls its own origin, which vercel.json rewrites
// to the production API — whatever the build was given. On 28 Nov a value
// meant for Preview builds (the staging API) reached a production build, and
// the live site sent every request to staging, where its origin is refused.
// Preview builds and local development still use VITE_API_BASE_URL.
export const PRODUCTION_HOSTS = ["finertia.hulage.in"];

export function apiBase(env = import.meta.env.VITE_API_BASE_URL, loc = globalThis.location) {
  if (loc && PRODUCTION_HOSTS.includes(loc.hostname)) return loc.origin;
  return env || "http://localhost:8000";
}

const BASE = apiBase();

/**
 * Turn FastAPI's `detail` into something a person can read.
 *
 * It arrives in two shapes. `HTTPException(detail="...")` gives a string, and
 * that has always worked. Every 422 — which is what a request becomes the
 * moment a parameter combination fails validation — gives an ARRAY of
 * `{loc, msg}` objects instead, and `new Error(array)` stringifies it to
 * "[object Object]". So the backend's written-out messages ("Date range is too
 * short: ~21 trading days available, but the momentum strategy needs 50 bars
 * to warm up") never reached the screen, and the errors the user could
 * actually fix were the only ones rendered as noise.
 */
function describeDetail(detail, status) {
  if (typeof detail === "string" && detail) return detail;

  const items = Array.isArray(detail) ? detail : detail && typeof detail === "object" ? [detail] : [];
  const lines = items
    .map((item) => {
      // Pydantic prefixes anything raised by a custom validator with
      // "Value error, ", which is machinery, not information.
      const msg = String(item?.msg || "").replace(/^Value error,\s*/, "");
      // loc is ["body"] for a whole-model check and ["body", "field"] for a
      // single field. Only the second has a name worth naming.
      const field = Array.isArray(item?.loc) ? item.loc.slice(1).join(".") : "";
      return field && msg ? `${field}: ${msg}` : msg;
    })
    .filter(Boolean);

  return lines.length ? lines.join("\n") : `HTTP ${status}`;
}

async function apiFetch(path, options = {}) {
  const token = await auth.currentUser?.getIdToken();
  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  let res;
  try {
    res = await fetch(`${BASE}${path}`, { ...options, headers });
  } catch {
    // fetch only rejects when the request never reached the server — the API is
    // down, or the origin was blocked by CORS. The browser's own message is
    // "Failed to fetch", which tells the user nothing actionable.
    throw new Error(
      `Cannot reach the API at ${BASE}. Check that the backend is running and that this origin is listed in ALLOWED_ORIGINS.`
    );
  }

  const data = await res.json().catch(() => ({ detail: "Unknown error" }));

  if (!res.ok) {
    const error = new Error(describeDetail(data.detail, res.status));
    error.status = res.status;
    // Present on 500s so a bug report can quote the id that keys the server
    // traceback; on 429s so the UI can say how long to wait.
    error.requestId = data.request_id || res.headers.get("X-Request-Id");
    error.retryAfter = Number(res.headers.get("Retry-After")) || null;
    throw error;
  }

  return data;
}

/** The generated client's transport: method, URL (path and query), JSON body. */
const send = (method, url, body) =>
  apiFetch(url, { method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });

export const runBacktest = (params) => genRunBacktest(send, { body: params });

/**
 * Heavy work runs as a job (backend/jobs.py): the server answers at once with
 * the job, and this asks after it until it is done, so a busy moment means
 * waiting in line rather than a refusal. `onStatus` hears "queued", "running"
 * and "done". Resolves with the result; a failed job rejects like a failed
 * request did, with the server's message and status. `onStart` hears the job
 * itself as soon as the server accepts it, so a caller can remember its id
 * and pick it up again with `resumeJob` (the workspace does, for a scorecard
 * still running when the user leaves).
 */
export const JOB_WAIT = { firstMs: 1000, laterMs: 2500, slowAfterMs: 15000, giveUpMs: 10 * 60 * 1000 };
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

export async function runJob(start, onStatus, onStart) {
  const job = await start();
  onStart?.(job);
  onStatus?.(job.status);
  return pollJob(job, onStatus);
}

/**
 * Follow a job already started (and paid for) by its id: GET /api/v1/jobs/{id}
 * until it is done, with no new submission. A job the server no longer knows
 * rejects with status 404.
 */
export async function resumeJob(jobId, onStatus) {
  const job = await genGetJob(send, { job_id: jobId });
  onStatus?.(job.status);
  return pollJob(job, onStatus);
}

async function pollJob(job, onStatus) {
  const began = Date.now();
  while (job.status === "queued" || job.status === "running") {
    const waited = Date.now() - began;
    if (waited > JOB_WAIT.giveUpMs) throw new Error("This is taking far longer than it should. Try again later.");
    await pause(waited > JOB_WAIT.slowAfterMs ? JOB_WAIT.laterMs : JOB_WAIT.firstMs);
    const next = await genGetJob(send, { job_id: job.id });
    if (next.status !== job.status) onStatus?.(next.status);
    job = next;
  }
  if (job.status === "done") return job.result;
  const error = new Error(describeDetail(job.error, job.error_status));
  error.status = job.error_status;
  throw error;
}

export const validateStrategy = (params, onStatus) =>
  runJob(() => genStartValidation(send, { body: params }), onStatus);

/** The scorecard for the run on screen. Costs 1 validation and 1 run. */
export const runScorecard = (params, onStatus, onStart) =>
  runJob(() => genStartScorecard(send, { body: params }), onStatus, onStart);

/** Pick up a scorecard job sent earlier, by its id. Sends no new job. */
export const resumeScorecard = (jobId, onStatus) => resumeJob(jobId, onStatus);

export const getPlans = () => genListPlans(send);

export const getUsage = () => genMyUsage(send);

export const exportMyData = () => genExportMyData(send);

// The server deletes only when `confirm` is the account's own email address.
export const deleteMyAccount = (confirm) => genDeleteMyAccount(send, { body: { confirm } });

/** Saved rules (backend/api/routes/saved_rules.py). */
export const listRules = () => genListRules(send);
export const saveRule = (name, rule) => genSaveRule(send, { body: { name, rule } });
export const updateRule = (id, changes) => genUpdateRule(send, { rule_id: id, body: changes });
export const deleteRule = (id) => genDeleteRule(send, { rule_id: id });

/** Watchlists (backend/api/routes/watchlists.py). */
export const listWatchlists = () => genListWatchlists(send);
export const saveWatchlist = (name, tickers) => genSaveWatchlist(send, { body: { name, tickers } });
export const updateWatchlist = (id, changes) => genUpdateWatchlist(send, { watchlist_id: id, body: changes });
export const deleteWatchlist = (id) => genDeleteWatchlist(send, { watchlist_id: id });

/** End-of-day alerts: a saved rule on a watchlist (backend/api/routes/alerts.py). */
export const listAlerts = () => genListAlerts(send);
export const saveAlert = (ruleId, watchlistId) =>
  genSaveAlert(send, { body: { rule_id: ruleId, watchlist_id: watchlistId } });
export const setAlertActive = (id, active) => genUpdateAlert(send, { alert_id: id, body: { active } });
export const deleteAlert = (id) => genDeleteAlert(send, { alert_id: id });

/**
 * One strategy across a tracked index, or across one of the user's watchlists
 * when `universe` is "watchlist" (backend/scan.py).
 */
export const runScan = (params, universe, watchlistId, onStatus) =>
  runJob(
    () =>
      genStartScan(send, {
        body: { ...params, universe, ...(universe === "watchlist" ? { watchlist_id: watchlistId } : {}) },
      }),
    onStatus
  );

export const runPortfolio = (params) => genRunPortfolio(send, { body: params });

export const validatePortfolio = (params, onStatus) =>
  runJob(() => genStartPortfolioValidation(send, { body: params }), onStatus);

export const compareRuns = (runIds) => genCompareRuns(send, { body: { run_ids: runIds } });

export const getHistory = (limit = 20, offset = 0) => genGetHistory(send, { limit, offset });

export const getHistoryRun = (runId) => genGetRun(send, { run_id: runId });

export const getAdminStats = () => genAdminStats(send);
export const getAdminFunnel = () => genAdminFunnel(send);

export const getAdminUsers = (limit = 50, offset = 0, search = "") =>
  genAdminUsers(send, { limit, offset, search });

export const updateUser = (uid, patch) => genAdminPatchUser(send, { target_uid: uid, body: patch });

export const getAdminRuns = (limit = 50, offset = 0, filters = {}) =>
  genAdminRuns(send, { limit, offset, uid: filters.uid, ticker: filters.ticker });
