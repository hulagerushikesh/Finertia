import React, { useState } from "react";
import { deleteWatchlist, saveWatchlist, updateWatchlist } from "../api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

/** "aapl, msft  nvda\nRELIANCE.NS" → ["AAPL", "MSFT", "NVDA", "RELIANCE.NS"]. */
export function parseTickers(text) {
  return [...new Set(text.split(/[\s,;]+/).map((t) => t.trim().toUpperCase()).filter(Boolean))];
}

const chip = (active) =>
  cn(
    "tap-safe rounded-md border px-3 py-1.5 text-sm transition-colors",
    active ? "border-pencil text-foreground bg-muted" : "border-border text-graphite hover:bg-muted/60"
  );

/**
 * The user's own lists of stocks, as scan choices beside the indexes, with a
 * small editor to make, change or delete one. The server checks every ticker
 * against the tracked indexes and says which it does not know.
 */
export default function Watchlists({ lists, max, maxTickers, selectedId, onSelect, onChange }) {
  // null: closed; "new": a new list; an id: that list.
  const [editing, setEditing] = useState(null);
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [confirming, setConfirming] = useState(false);

  function open(list) {
    setEditing(list ? list.id : "new");
    setName(list ? list.name : "");
    setText(list ? list.tickers.join(", ") : "");
    setError(null);
    setConfirming(false);
  }

  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const tickers = parseTickers(text);
      const saved =
        editing === "new" ? await saveWatchlist(name, tickers) : await updateWatchlist(editing, { name, tickers });
      onChange([saved, ...lists.filter((l) => l.id !== saved.id)]);
      onSelect(saved.id);
      setEditing(null);
    } catch (err) {
      setError(err.message || "The list was not saved.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    setBusy(true);
    setError(null);
    try {
      await deleteWatchlist(editing);
      onChange(lists.filter((l) => l.id !== editing));
      if (selectedId === editing) onSelect(null);
      setEditing(null);
    } catch (err) {
      setError(err.message || "The list was not deleted.");
    } finally {
      setBusy(false);
    }
  }

  const count = parseTickers(text).length;

  return (
    <div className="mt-4">
      <div className="flex flex-wrap items-center gap-3" role="group" aria-label="Your watchlists">
        <span className="text-xs text-graphite">Your lists</span>
        {lists.map((l) => (
          <button
            key={l.id}
            type="button"
            aria-pressed={selectedId === l.id}
            onClick={() => onSelect(l.id)}
            className={chip(selectedId === l.id)}
          >
            {l.name} <span className="text-faint">· {l.tickers.length}</span>
          </button>
        ))}
        {selectedId && editing === null && (
          <button
            type="button"
            className="text-xs text-pencil hover:underline"
            onClick={() => open(lists.find((l) => l.id === selectedId))}
          >
            Edit this list
          </button>
        )}
        {editing === null && lists.length < max && (
          <button type="button" className="text-xs text-pencil hover:underline" onClick={() => open(null)}>
            {lists.length ? "New list" : "Make a list of your own stocks"}
          </button>
        )}
      </div>

      {editing !== null && (
        <form onSubmit={save} className="sheet p-4 mt-3 max-w-xl space-y-3" aria-label="Watchlist">
          <label className="block text-xs text-graphite">
            Name
            <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={60} className="mt-1" required />
          </label>
          <label className="block text-xs text-graphite">
            Stocks, separated by commas or spaces
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={3}
              className="mt-1 w-full rounded-md border border-input bg-background px-3 py-2 text-sm font-mono text-foreground"
              placeholder="AAPL, MSFT, RELIANCE.NS"
            />
          </label>
          <p className="text-2xs text-faint">
            {count} of up to {maxTickers}. From the S&amp;P 500, Nasdaq-100, Nifty 50 and Nifty Next 50, whose
            prices are stored each night. Indian stocks end in .NS.
          </p>
          {error && (
            <p className="text-sm text-loss whitespace-pre-line" role="alert">
              {error}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" size="sm" disabled={busy}>
              Save list
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(null)} disabled={busy}>
              Cancel
            </Button>
            {editing !== "new" &&
              (confirming ? (
                <Button type="button" size="sm" variant="destructive" className="ml-auto" onClick={remove} disabled={busy}>
                  Delete it for good
                </Button>
              ) : (
                <Button type="button" size="sm" variant="ghost" className="ml-auto text-loss" onClick={() => setConfirming(true)}>
                  Delete list
                </Button>
              ))}
          </div>
        </form>
      )}
    </div>
  );
}
