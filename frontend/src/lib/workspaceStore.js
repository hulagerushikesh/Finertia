/**
 * The last workspace state — config, result, validation, tab — kept in memory
 * so leaving the workspace (to History, Profile, anywhere) and coming back
 * shows the run you left, instead of an empty panel and a re-run that costs a
 * monthly run and a duplicate History row (tester report, 13 Oct).
 *
 * Memory only, deliberately: it survives navigation inside the tab, not a
 * reload or a closed tab, and nothing is written to disk on a shared computer.
 * Keyed by uid, and cleared when the account signs out (AuthContext), so one
 * account never sees another's run.
 */
let saved = null; // { uid, state }

export function loadWorkspace(uid) {
  return saved && saved.uid === uid ? saved.state : null;
}

/** Merge `patch` into the saved state; a different uid starts afresh. */
export function saveWorkspace(uid, patch) {
  const base = saved && saved.uid === uid ? saved.state : {};
  saved = { uid, state: { ...base, ...patch } };
}

/**
 * The scorecard kept by "Keep to compare": { result, cfg }, one at a time
 * (brief 2026-12-31-compare-two-rules). Held apart from the workspace because
 * a History re-run starts the workspace afresh but keeps this card (AC7).
 * Memory only and keyed by uid, like the workspace, and cleared with it.
 */
let keptCard = null; // { uid, card }

export function loadKeptCard(uid) {
  return keptCard && keptCard.uid === uid ? keptCard.card : null;
}

export function saveKeptCard(uid, card) {
  keptCard = card ? { uid, card } : null;
}

export function clearWorkspace() {
  saved = null;
  keptCard = null;
}
