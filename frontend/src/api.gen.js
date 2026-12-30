// GENERATED from frontend/openapi.json by backend/api_contract.py. Do not edit:
// change the route, then run `cd backend && python -m api_contract write`.
// CI fails when this file or the schema is out of date.
/* eslint-disable */

/**
 * @typedef {Object} AlertIn
 * @property {string} rule_id
 * @property {string} watchlist_id
 */

/**
 * @typedef {Object} AlertPatch
 * @property {boolean} active
 */

/**
 * @typedef {Object} BacktestRequest
 * @property {string} ticker
 * @property {string} start
 * @property {string} end
 * @property {string} [strategy] Default "momentum".
 * @property {number} [transaction_cost] Default 0.001.
 * @property {number} [momentum_lookback] Default 20.
 * @property {number} [ma_window] Default 50.
 * @property {number} [momentum_threshold] Default 0.02.
 * @property {number} [macd_fast] Default 12.
 * @property {number} [macd_slow] Default 26.
 * @property {number} [macd_signal] Default 9.
 * @property {number} [bb_window] Default 20.
 * @property {number} [bb_std] Default 2.0.
 * @property {(Object<string, *>|null)} [rule]
 * @property {(number|null)} [stop_loss]
 * @property {(number|null)} [take_profit]
 * @property {string} [sizing] Default "fixed".
 * @property {number} [target_vol] Default 0.15.
 * @property {number} [vol_window] Default 20.
 * @property {number} [max_leverage] Default 2.0.
 * @property {string} [cost_model] Default "flat".
 * @property {number} [slippage_bps] Default 2.0.
 * @property {(number|null)} [trade_size_inr]
 * @property {string} [sides] Default "both".
 */

/**
 * @typedef {Object} CompareRequest
 * @property {Array<string>} run_ids
 */

/**
 * @typedef {Object} DeleteAccountRequest
 * @property {string} confirm
 */

/**
 * @typedef {Object} PortfolioRequest
 * @property {string} ticker
 * @property {string} start
 * @property {string} end
 * @property {string} [strategy] Default "momentum".
 * @property {number} [transaction_cost] Default 0.001.
 * @property {number} [momentum_lookback] Default 20.
 * @property {number} [ma_window] Default 50.
 * @property {number} [momentum_threshold] Default 0.02.
 * @property {number} [macd_fast] Default 12.
 * @property {number} [macd_slow] Default 26.
 * @property {number} [macd_signal] Default 9.
 * @property {number} [bb_window] Default 20.
 * @property {number} [bb_std] Default 2.0.
 * @property {(Object<string, *>|null)} [rule]
 * @property {(number|null)} [stop_loss]
 * @property {(number|null)} [take_profit]
 * @property {string} [sizing] Default "fixed".
 * @property {number} [target_vol] Default 0.15.
 * @property {number} [vol_window] Default 20.
 * @property {number} [max_leverage] Default 2.0.
 * @property {string} [cost_model] Default "flat".
 * @property {number} [slippage_bps] Default 2.0.
 * @property {(number|null)} [trade_size_inr]
 * @property {string} [sides] Default "both".
 * @property {Array<string>} tickers
 * @property {string} [weighting] Default "equal".
 * @property {number} [weight_window] Default 60.
 * @property {number} [max_weight] Default 1.0.
 */

/**
 * @typedef {Object} PortfolioValidateRequest
 * @property {string} ticker
 * @property {string} start
 * @property {string} end
 * @property {string} [strategy] Default "momentum".
 * @property {number} [transaction_cost] Default 0.001.
 * @property {number} [momentum_lookback] Default 20.
 * @property {number} [ma_window] Default 50.
 * @property {number} [momentum_threshold] Default 0.02.
 * @property {number} [macd_fast] Default 12.
 * @property {number} [macd_slow] Default 26.
 * @property {number} [macd_signal] Default 9.
 * @property {number} [bb_window] Default 20.
 * @property {number} [bb_std] Default 2.0.
 * @property {(Object<string, *>|null)} [rule]
 * @property {(number|null)} [stop_loss]
 * @property {(number|null)} [take_profit]
 * @property {string} [sizing] Default "fixed".
 * @property {number} [target_vol] Default 0.15.
 * @property {number} [vol_window] Default 20.
 * @property {number} [max_leverage] Default 2.0.
 * @property {string} [cost_model] Default "flat".
 * @property {number} [slippage_bps] Default 2.0.
 * @property {(number|null)} [trade_size_inr]
 * @property {string} [sides] Default "both".
 * @property {Array<string>} tickers
 * @property {string} [weighting] Default "equal".
 * @property {number} [weight_window] Default 60.
 * @property {number} [max_weight] Default 1.0.
 * @property {number} [split_ratio] Default 0.7.
 * @property {number} [permutation_trials] Default 500.
 */

/**
 * @typedef {Object} SavedRuleIn
 * @property {string} name
 * @property {Object<string, *>} rule
 */

/**
 * @typedef {Object} SavedRulePatch
 * @property {(string|null)} [name]
 * @property {(Object<string, *>|null)} [rule]
 */

/**
 * @typedef {Object} ScanRequest
 * @property {string} ticker
 * @property {string} start
 * @property {string} end
 * @property {string} [strategy] Default "momentum".
 * @property {number} [transaction_cost] Default 0.001.
 * @property {number} [momentum_lookback] Default 20.
 * @property {number} [ma_window] Default 50.
 * @property {number} [momentum_threshold] Default 0.02.
 * @property {number} [macd_fast] Default 12.
 * @property {number} [macd_slow] Default 26.
 * @property {number} [macd_signal] Default 9.
 * @property {number} [bb_window] Default 20.
 * @property {number} [bb_std] Default 2.0.
 * @property {(Object<string, *>|null)} [rule]
 * @property {(number|null)} [stop_loss]
 * @property {(number|null)} [take_profit]
 * @property {string} [sizing] Default "fixed".
 * @property {number} [target_vol] Default 0.15.
 * @property {number} [vol_window] Default 20.
 * @property {number} [max_leverage] Default 2.0.
 * @property {string} [cost_model] Default "flat".
 * @property {number} [slippage_bps] Default 2.0.
 * @property {(number|null)} [trade_size_inr]
 * @property {string} [sides] Default "both".
 * @property {string} universe
 * @property {(string|null)} [watchlist_id]
 */

/**
 * @typedef {Object} UserPatch
 * @property {(boolean|null)} [isActive]
 * @property {(string|null)} [role]
 * @property {(string|null)} [plan]
 */

/**
 * @typedef {Object} ValidateRequest
 * @property {string} ticker
 * @property {string} start
 * @property {string} end
 * @property {string} [strategy] Default "momentum".
 * @property {number} [transaction_cost] Default 0.001.
 * @property {number} [momentum_lookback] Default 20.
 * @property {number} [ma_window] Default 50.
 * @property {number} [momentum_threshold] Default 0.02.
 * @property {number} [macd_fast] Default 12.
 * @property {number} [macd_slow] Default 26.
 * @property {number} [macd_signal] Default 9.
 * @property {number} [bb_window] Default 20.
 * @property {number} [bb_std] Default 2.0.
 * @property {(Object<string, *>|null)} [rule]
 * @property {(number|null)} [stop_loss]
 * @property {(number|null)} [take_profit]
 * @property {string} [sizing] Default "fixed".
 * @property {number} [target_vol] Default 0.15.
 * @property {number} [vol_window] Default 20.
 * @property {number} [max_leverage] Default 2.0.
 * @property {string} [cost_model] Default "flat".
 * @property {number} [slippage_bps] Default 2.0.
 * @property {(number|null)} [trade_size_inr]
 * @property {string} [sides] Default "both".
 * @property {number} [split_ratio] Default 0.7.
 * @property {number} [permutation_trials] Default 500.
 * @property {number} [rolling_folds] Default 4.
 */

/**
 * @typedef {Object} WatchlistIn
 * @property {string} name
 * @property {Array<string>} tickers
 */

/**
 * @typedef {Object} WatchlistPatch
 * @property {(string|null)} [name]
 * @property {(Array<string>|null)} [tickers]
 */

/**
 * Builds the URL and hands it to `send(method, url, body)`.
 * An argument the operation does not take, or a required one left out,
 * rejects here rather than reaching the server as a confusing 422.
 */
async function call(send, method, template, args, op) {
  const known = new Set([...op.path, ...op.query, ...(op.body ? ["body"] : [])]);
  for (const key of Object.keys(args)) {
    if (!known.has(key)) throw new Error(`${op.id}: unknown argument "${key}"`);
  }
  for (const key of op.required) {
    if (args[key] === undefined) throw new Error(`${op.id}: "${key}" is required`);
  }
  const path = template.replace(/\{(\w+)\}/g, (_, key) => encodeURIComponent(String(args[key])));
  const query = new URLSearchParams();
  for (const key of op.query) {
    const value = args[key];
    if (value !== undefined && value !== null && value !== "") query.append(key, String(value));
  }
  const qs = query.toString();
  return send(method, qs ? `${path}?${qs}` : path, op.body ? args.body : undefined);
}

/**
 * GET /api/v1/health: Health check endpoint — no auth required.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const health = (send, args = {}) =>
  call(send, "GET", "/api/v1/health", args, {"id": "health", "path": [], "query": [], "required": [], "body": false});

/**
 * GET /api/v1/plans: Plan tiers for the pricing page — no auth required.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const listPlans = (send, args = {}) =>
  call(send, "GET", "/api/v1/plans", args, {"id": "list_plans", "path": [], "query": [], "required": [], "body": false});

/**
 * GET /api/v1/strategies: Available strategies and their parameter names — no auth required.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const listStrategies = (send, args = {}) =>
  call(send, "GET", "/api/v1/strategies", args, {"id": "list_strategies", "path": [], "query": [], "required": [], "body": false});

/**
 * GET /api/v1/me/usage: Current plan, quota consumption, and entitlements for the caller.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const myUsage = (send, args = {}) =>
  call(send, "GET", "/api/v1/me/usage", args, {"id": "my_usage", "path": [], "query": [], "required": [], "body": false});

/**
 * GET /api/v1/me/export: Everything stored about the caller, as a JSON download (DPDP: access).
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const exportMyData = (send, args = {}) =>
  call(send, "GET", "/api/v1/me/export", args, {"id": "export_my_data", "path": [], "query": [], "required": [], "body": false});

/**
 * DELETE /api/v1/me: Delete the caller's account and every document that belongs to it
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: DeleteAccountRequest}} args
 */
export const deleteMyAccount = (send, args) =>
  call(send, "DELETE", "/api/v1/me", args, {"id": "delete_my_account", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/backtest: Run a backtest for the selected strategy and persist results to Firestore.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: BacktestRequest}} args
 */
export const runBacktest = (send, args) =>
  call(send, "POST", "/api/v1/backtest", args, {"id": "run_backtest", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/jobs/validate: POST /validate as a job: answered at once with the job; the result
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: ValidateRequest}} args
 */
export const startValidation = (send, args) =>
  call(send, "POST", "/api/v1/jobs/validate", args, {"id": "start_validation", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/jobs/portfolio-validate: POST /portfolio/validate as a job.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: PortfolioValidateRequest}} args
 */
export const startPortfolioValidation = (send, args) =>
  call(send, "POST", "/api/v1/jobs/portfolio-validate", args, {"id": "start_portfolio_validation", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/validate: Run the two overfitting checks a single backtest cannot answer.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: ValidateRequest}} args
 */
export const validateStrategy = (send, args) =>
  call(send, "POST", "/api/v1/validate", args, {"id": "validate_strategy", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/portfolio/validate: The overfitting checks, asked of the whole book.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: PortfolioValidateRequest}} args
 */
export const validatePortfolio = (send, args) =>
  call(send, "POST", "/api/v1/portfolio/validate", args, {"id": "validate_portfolio", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/portfolio: Run one strategy across several tickers and combine the legs.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: PortfolioRequest}} args
 */
export const runPortfolio = (send, args) =>
  call(send, "POST", "/api/v1/portfolio", args, {"id": "run_portfolio", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/compare: Recompute several stored runs so their equity curves can be overlaid.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: CompareRequest}} args
 */
export const compareRuns = (send, args) =>
  call(send, "POST", "/api/v1/compare", args, {"id": "compare_runs", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * GET /api/v1/history: Return paginated backtest history for the authenticated user.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{limit?: number, offset?: number}} args
 */
export const getHistory = (send, args = {}) =>
  call(send, "GET", "/api/v1/history", args, {"id": "get_history", "path": [], "query": ["limit", "offset"], "required": [], "body": false});

/**
 * GET /api/v1/history/{run_id}: Fetch a single run by ID — only the owner or an admin may access it.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{run_id: string}} args
 */
export const getRun = (send, args) =>
  call(send, "GET", "/api/v1/history/{run_id}", args, {"id": "get_run", "path": ["run_id"], "query": [], "required": ["run_id"], "body": false});

/**
 * GET /api/v1/admin/stats: Return platform-wide statistics — admin only.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const adminStats = (send, args = {}) =>
  call(send, "GET", "/api/v1/admin/stats", args, {"id": "admin_stats", "path": [], "query": [], "required": [], "body": false});

/**
 * GET /api/v1/admin/funnel: Sign-up to return, by week of sign-up (funnel.py) — admin only.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const adminFunnel = (send, args = {}) =>
  call(send, "GET", "/api/v1/admin/funnel", args, {"id": "admin_funnel", "path": [], "query": [], "required": [], "body": false});

/**
 * GET /api/v1/admin/users: Return paginated user list — admin only.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{limit?: number, offset?: number, search?: (string|null)}} args
 */
export const adminUsers = (send, args = {}) =>
  call(send, "GET", "/api/v1/admin/users", args, {"id": "admin_users", "path": [], "query": ["limit", "offset", "search"], "required": [], "body": false});

/**
 * PATCH /api/v1/admin/users/{target_uid}: Update isActive, role or plan on a user document — admin only.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{target_uid: string, body: UserPatch}} args
 */
export const adminPatchUser = (send, args) =>
  call(send, "PATCH", "/api/v1/admin/users/{target_uid}", args, {"id": "admin_patch_user", "path": ["target_uid"], "query": [], "required": ["target_uid", "body"], "body": true});

/**
 * GET /api/v1/admin/runs: Return paginated run list with optional filters — admin only.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{limit?: number, offset?: number, uid?: (string|null), ticker?: (string|null)}} args
 */
export const adminRuns = (send, args = {}) =>
  call(send, "GET", "/api/v1/admin/runs", args, {"id": "admin_runs", "path": [], "query": ["limit", "offset", "uid", "ticker"], "required": [], "body": false});

/**
 * POST /api/v1/admin/sentry-test: Raise an error on purpose to prove reporting works end to end — admin only.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const adminSentryTest = (send, args = {}) =>
  call(send, "POST", "/api/v1/admin/sentry-test", args, {"id": "admin_sentry_test", "path": [], "query": [], "required": [], "body": false});

/**
 * POST /api/v1/scan: The strategy on every stock in the index, with luck-corrected counts.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: ScanRequest}} args
 */
export const runScan = (send, args) =>
  call(send, "POST", "/api/v1/scan", args, {"id": "run_scan", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * POST /api/v1/jobs/scan: POST /scan as a job: answered at once; the result arrives on
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: ScanRequest}} args
 */
export const startScan = (send, args) =>
  call(send, "POST", "/api/v1/jobs/scan", args, {"id": "start_scan", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * GET /api/v1/rules: List Rules
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const listRules = (send, args = {}) =>
  call(send, "GET", "/api/v1/rules", args, {"id": "list_rules", "path": [], "query": [], "required": [], "body": false});

/**
 * POST /api/v1/rules: Save Rule
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: SavedRuleIn}} args
 */
export const saveRule = (send, args) =>
  call(send, "POST", "/api/v1/rules", args, {"id": "save_rule", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * PATCH /api/v1/rules/{rule_id}: Update Rule
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{rule_id: string, body: SavedRulePatch}} args
 */
export const updateRule = (send, args) =>
  call(send, "PATCH", "/api/v1/rules/{rule_id}", args, {"id": "update_rule", "path": ["rule_id"], "query": [], "required": ["rule_id", "body"], "body": true});

/**
 * DELETE /api/v1/rules/{rule_id}: Delete Rule
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{rule_id: string}} args
 */
export const deleteRule = (send, args) =>
  call(send, "DELETE", "/api/v1/rules/{rule_id}", args, {"id": "delete_rule", "path": ["rule_id"], "query": [], "required": ["rule_id"], "body": false});

/**
 * GET /api/v1/watchlists: List Watchlists
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const listWatchlists = (send, args = {}) =>
  call(send, "GET", "/api/v1/watchlists", args, {"id": "list_watchlists", "path": [], "query": [], "required": [], "body": false});

/**
 * POST /api/v1/watchlists: Save Watchlist
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: WatchlistIn}} args
 */
export const saveWatchlist = (send, args) =>
  call(send, "POST", "/api/v1/watchlists", args, {"id": "save_watchlist", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * PATCH /api/v1/watchlists/{watchlist_id}: Update Watchlist
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{watchlist_id: string, body: WatchlistPatch}} args
 */
export const updateWatchlist = (send, args) =>
  call(send, "PATCH", "/api/v1/watchlists/{watchlist_id}", args, {"id": "update_watchlist", "path": ["watchlist_id"], "query": [], "required": ["watchlist_id", "body"], "body": true});

/**
 * DELETE /api/v1/watchlists/{watchlist_id}: Delete Watchlist
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{watchlist_id: string}} args
 */
export const deleteWatchlist = (send, args) =>
  call(send, "DELETE", "/api/v1/watchlists/{watchlist_id}", args, {"id": "delete_watchlist", "path": ["watchlist_id"], "query": [], "required": ["watchlist_id"], "body": false});

/**
 * GET /api/v1/alerts: List Alerts
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{}} [args]
 */
export const listAlerts = (send, args = {}) =>
  call(send, "GET", "/api/v1/alerts", args, {"id": "list_alerts", "path": [], "query": [], "required": [], "body": false});

/**
 * POST /api/v1/alerts: Save Alert
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: AlertIn}} args
 */
export const saveAlert = (send, args) =>
  call(send, "POST", "/api/v1/alerts", args, {"id": "save_alert", "path": [], "query": [], "required": ["body"], "body": true});

/**
 * PATCH /api/v1/alerts/{alert_id}: Update Alert
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{alert_id: string, body: AlertPatch}} args
 */
export const updateAlert = (send, args) =>
  call(send, "PATCH", "/api/v1/alerts/{alert_id}", args, {"id": "update_alert", "path": ["alert_id"], "query": [], "required": ["alert_id", "body"], "body": true});

/**
 * DELETE /api/v1/alerts/{alert_id}: Delete Alert
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{alert_id: string}} args
 */
export const deleteAlert = (send, args) =>
  call(send, "DELETE", "/api/v1/alerts/{alert_id}", args, {"id": "delete_alert", "path": ["alert_id"], "query": [], "required": ["alert_id"], "body": false});

/**
 * GET /api/v1/jobs/{job_id}: The caller's own job: its status, and its result once done.
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{job_id: string}} args
 */
export const getJob = (send, args) =>
  call(send, "GET", "/api/v1/jobs/{job_id}", args, {"id": "get_job", "path": ["job_id"], "query": [], "required": ["job_id"], "body": false});

/**
 * POST /api/v1/jobs/scorecard: Your rule's scorecard as a job: answered at once with the job; the
 * @param {(method: string, url: string, body?: *) => Promise<*>} send
 * @param {{body: ValidateRequest}} args
 */
export const startScorecard = (send, args) =>
  call(send, "POST", "/api/v1/jobs/scorecard", args, {"id": "start_scorecard", "path": [], "query": [], "required": ["body"], "body": true});
