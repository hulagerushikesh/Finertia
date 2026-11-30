import React, { useState } from "react";
import { deleteAlert, saveAlert, setAlertActive } from "../api";
import { Button } from "@/components/ui/button";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const day = (iso) => {
  const [, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]}`;
};

/** One line on what the last evening's check found. */
export function lastRunText(run) {
  if (!run) return "Not checked yet. The first check is after the next close.";
  const events = run.events || [];
  if (events.length === 0) return `Checked ${day(run.date)}: no stock changed position.`;
  const of = (kind) => events.filter((e) => e.kind === kind).map((e) => e.ticker);
  const parts = [];
  if (of("entry").length) parts.push(`entry met on ${of("entry").join(", ")}`);
  if (of("exit").length) parts.push(`exit met on ${of("exit").join(", ")}`);
  return `Checked ${day(run.date)}: ${parts.join("; ")}.${run.emailed ? " Emailed." : ""}`;
}

/**
 * End-of-day alerts: one of the user's saved rules on one of their lists,
 * checked each evening after the nightly price load (backend/alerts.py).
 * An alert reports a change of position only, in the rule's own terms.
 */
/** What a member still needs before an alert can be added. Shown, not hidden,
 * so a new member can find alerts at all. */
export function howToAdd(hasRules, hasLists) {
  if (!hasRules && !hasLists)
    return "An alert needs a saved rule and a list of your own stocks. Save a rule in the Workspace, then make a list above.";
  if (!hasRules) return "An alert needs a saved rule. Save one in the Workspace, then choose it above.";
  if (!hasLists) return "An alert needs a list of your own stocks. Make one above.";
  return "To add one, choose a saved rule and one of your lists above.";
}

export default function Alerts({ state, rule, list, hasRules = true, hasLists = true, onChange }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [confirming, setConfirming] = useState(null);
  const { alerts, max, emails } = state;
  const exists = rule && list && alerts.some((a) => a.rule_id === rule.id && a.watchlist_id === list.id);

  async function act(fn) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err.message || "That did not work.");
    } finally {
      setBusy(false);
      setConfirming(null);
    }
  }

  const add = () =>
    act(async () => {
      const made = await saveAlert(rule.id, list.id);
      onChange([made, ...alerts]);
    });
  const toggle = (a) =>
    act(async () => {
      const changed = await setAlertActive(a.id, !a.active);
      onChange(alerts.map((x) => (x.id === a.id ? changed : x)));
    });
  const remove = (a) =>
    act(async () => {
      await deleteAlert(a.id);
      onChange(alerts.filter((x) => x.id !== a.id));
    });

  return (
    <section className="sheet p-4 mt-6 max-w-3xl" aria-label="Evening alerts">
      <h2 className="text-sm font-medium text-foreground">Evening alerts</h2>
      <p className="text-2xs text-faint mt-1 leading-relaxed">
        After each day&rsquo;s close, Finertia runs your saved rule on every stock in your list and notes where
        it entered or exited.{" "}
        {emails
          ? "The result is emailed to your account's address once it is verified, and shown here."
          : "Emails are not switched on yet; each evening's result shows here."}{" "}
        It says what your own rule did on past prices. It is not advice.
      </p>

      {alerts.length > 0 && (
        <ul className="mt-3 divide-y divide-border">
          {alerts.map((a) => (
            <li key={a.id} className="py-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm" data-testid="alert-row">
              <span className="text-foreground">
                &ldquo;{a.rule_name}&rdquo; on &ldquo;{a.watchlist_name}&rdquo;
              </span>
              {!a.active && <span className="text-2xs text-faint">paused</span>}
              <span className="text-xs text-graphite basis-full">{lastRunText(a.lastRun)}</span>
              <span className="flex gap-2 basis-full">
                <Button size="sm" variant="ghost" disabled={busy} onClick={() => toggle(a)}>
                  {a.active ? "Pause" : "Resume"}
                </Button>
                {confirming === a.id ? (
                  <Button size="sm" variant="destructive" disabled={busy} onClick={() => remove(a)}>
                    Delete it for good
                  </Button>
                ) : (
                  <Button size="sm" variant="ghost" className="text-loss" disabled={busy} onClick={() => setConfirming(a.id)}>
                    Delete alert
                  </Button>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-3">
        {rule && list ? (
          exists ? (
            <p className="text-xs text-graphite">You already have this alert.</p>
          ) : alerts.length >= max ? (
            <p className="text-xs text-graphite">You have {max} alerts, the most there can be. Delete one to add another.</p>
          ) : (
            <Button size="sm" disabled={busy} onClick={add}>
              Alert me on &ldquo;{rule.name}&rdquo; for &ldquo;{list.name}&rdquo;
            </Button>
          )
        ) : (
          <p className="text-xs text-graphite">{howToAdd(hasRules, hasLists)}</p>
        )}
      </div>
      {error && (
        <p className="text-sm text-loss mt-2" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
