"""Your rule's scorecard: the pieces of the card, in one place.

The scorecard puts four results on one card: the rule against holding the
stock, the validation's checks, the rule across today's Nifty 50 and across
the Nifty 50's members at the time, and the cost headroom. Two things build
that card: the course's figures (scripts/build_course_figures.py, offline)
and the workspace's button (api/routes/scorecard.py, a queued job). Both
read every line from here, so the course and the app cannot disagree.

`verdict_card` mirrors frontend/src/components/VerdictCard.jsx in full: the
same checks, the same names, the same tones and the same badge. A shared
fixture (tests/fixtures/verdict_cases.json) holds the two equal; change one
and the other together.

Returns are fractions (2.0375 = +203.75%); costs are fractions per side.
Rounded to what the pages display from: returns and headroom to 4 places,
costs to 6 (whole basis points stay exact).
"""

from __future__ import annotations

# ---------------------------------------------------------------- rounding


def r4(x):
    return None if x is None else round(float(x), 4)


def r6(x):
    return None if x is None else round(float(x), 6)


# ------------------------------------------------------------ verdict card
#
# VerdictCard.jsx's CHECKS: (id, name, how to read the verdict, verdict ->
# tone). A verdict the table does not know reads "faint", as on the page.

def _wf(d):
    return d.get("walk_forward") or {}


def _computable_verdict(block):
    return block.get("verdict") if (block or {}).get("computable") else None


CHECKS = (
    ("walk-forward", "Unseen data", lambda d: _wf(d).get("verdict"),
     {"held_up": "gain", "weakened": "warn", "overfit": "loss", "failed": "loss", "inconclusive": "faint"}),
    ("rolling", "Every split",
     lambda d: (d["rolling_walk_forward"].get("verdict")
                if d.get("rolling_walk_forward") and d["rolling_walk_forward"].get("computable") is not False
                else None),
     {"consistent": "gain", "regime_dependent": "warn", "failed": "loss"}),
    ("deflated", "Search correction", lambda d: _computable_verdict(_wf(d).get("deflated")),
     {"significant": "gain", "marginal": "warn", "not_significant": "loss", "noise": "loss",
      "inconclusive": "faint"}),
    ("overfitting", "Overfit odds", lambda d: _computable_verdict(_wf(d).get("overfitting")),
     {"robust": "gain", "acceptable": "gain", "fragile": "warn", "overfit": "loss"}),
    ("snooping", "Whole grid", lambda d: _computable_verdict(_wf(d).get("snooping")),
     {"grid_beats_benchmark": "gain", "weak_evidence": "warn", "no_evidence": "loss"}),
    ("timing", "Timing vs luck",
     lambda d: ("yes" if d["permutation"].get("significant") else "no") if d.get("permutation") else None,
     {"yes": "gain", "no": "loss"}),
)

# A user's own rule has no search behind it, so two checks are named for what
# they measure for one rule (VerdictCard.jsx's RULE_NAMES).
RULE_NAMES = {"deflated": "Above zero", "snooping": "Against holding"}


def read_checks(d: dict) -> list[tuple[str, str, str]]:
    """Every check that ran, as (id, name, tone), in the page's order."""
    fixed = d.get("strategy") == "rules"
    out = []
    for cid, name, read, tones in CHECKS:
        v = read(d)
        if v is None:
            continue
        out.append((cid, (fixed and RULE_NAMES.get(cid)) or name, tones.get(v, "faint")))
    return out


def verdict_card(d: dict) -> dict:
    """The count, badge and check tones VerdictCard.jsx shows for a
    validation body (what POST /validate returns). Only "gain" counts as
    passed; "faint" is not counted at all."""
    checks = read_checks(d)
    counted = [t for _, _, t in checks if t != "faint"]
    failed = counted.count("loss")
    wf_failed = any(cid == "walk-forward" and t == "loss" for cid, _, t in checks)
    if not counted:
        badge = "Nothing to judge"
    elif wf_failed or failed * 2 >= len(counted):
        badge = "Not proven"
    elif failed or counted.count("warn"):
        badge = "Mixed"
    else:
        badge = "Holds up"
    return {"passed": counted.count("gain"), "counted": len(counted), "badge": badge,
            "checks": {name: t for _, name, t in checks}}


def earlier_later(d: dict) -> dict:
    """The walk-forward's earlier and later part, as total returns."""
    wf = _wf(d)
    return {"earlier": r4((wf.get("best_in_sample") or {}).get("total_return")),
            "later": r4((wf.get("best_out_of_sample") or {}).get("total_return"))}


# ------------------------------------------------------- holding and cost


def holding_total_return(full: dict, prices=None):
    """Holding the stock over the backtest's own bars (no costs on a
    buy-and-hold), from the backtest body's equity curve."""
    curve = full.get("equity_curve") or []
    if curve and "benchmark" in curve[0]:
        return r4(curve[-1]["benchmark"] / curve[0]["benchmark"] - 1)
    close = prices["Close"]
    return r4(float(close.iloc[-1]) / float(close.iloc[0]) - 1)


def holding_line(metrics: dict, full: dict) -> dict:
    return {"rule_total_return": r4(metrics["total_return"]),
            "holding_total_return": holding_total_return(full),
            "trades": int(metrics["num_trades"])}


def cost_line(cs: dict) -> dict:
    """The backtest's cost_sensitivity block, as the card prints it.
    `breakeven` is 0 and `headroom` None when the rule loses before costs;
    both None when it never trades (costs.breakeven_cost)."""
    return {"assumed": r6(cs["assumed_cost"]), "breakeven": r6(cs.get("breakeven_cost")),
            "headroom": r4(cs.get("headroom")), "status": cs["status"]}


# ------------------------------------------------------------- scan rows


def scan_tasks(universe: dict, start: str, end: str):
    """One task per scan row: (ticker, member_from, member_to).

    A today's-list scan tests each stock over the whole range. A
    members-at-the-time list (one with "companies") tests each company only
    while it was a member: one row per membership spell, clipped to the
    range; a spell wholly outside the range is not part of the scan. A
    company that can no longer be priced is returned in `unpriced`, one
    entry per spell, instead of as a task.

    Returns (tasks, unpriced), unpriced as
    [{"ticker", "name", "member_from", "member_to"}].
    """
    if "companies" not in universe:
        return [(t, None, None) for t in universe["tickers"]], []
    tasks, unpriced = [], []
    for c in universe["companies"]:
        for a, b in c["spells"]:
            lo, hi = max(a, start), min(b or end, end)
            if lo >= hi:
                continue
            if not c["priced"]:
                unpriced.append({"ticker": c["ticker"], "name": c.get("name", c["ticker"]),
                                 "member_from": lo, "member_to": hi})
                continue
            tasks.append((c["ticker"], lo, hi))
    return tasks, unpriced


def scan_line(body: dict) -> dict:
    """One scan's line on the card, from the body POST /scan returns.

    The card prints `beats_holding` of `tested_against_holding`; `ran` is a
    different number (a member can run but have no test against holding).
    `unpriced` is counted in `skipped`."""
    s = body["summary"]
    return {
        "universe": body["universe"], "universe_title": body["universe_title"],
        "universe_as_of": body["universe_as_of"],
        "beats_holding": int(s["beats_holding"]), "tested_against_holding": int(s["tested_against_holding"]),
        "ran": int(s["ran"]), "skipped": int(s["skipped"]), "unpriced": len(body.get("unpriced") or []),
        "expected_by_chance": float(s["expected_by_chance"]), "survives_correction": int(s["survives_correction"]),
    }
