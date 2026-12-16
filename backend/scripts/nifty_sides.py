"""How the four Nifty survivors beat holding: long days, short days, and cash.

    cd backend && .venv/bin/python scripts/nifty_sides.py           # the run
    cd backend && .venv/bin/python scripts/nifty_sides.py --check   # re-run, exit 1 if a published Sharpe no longer matches

The study first said the survivors won by "sitting in cash" through a long
decline. The rules are long and short, and MACD is never flat, so that could
not be right. This counts the days on each side and scores each rule again
with its short positions held as cash instead ("long_only"), with nothing
re-tuned: the parameters are the ones nifty-funnel.json saved.

Output: planning/research/nifty-sides.json.
"""

import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import offline_api  # noqa: E402,F401  (sets PRICE_CACHE=off before data is imported)
from nifty_study import COSTS, END, START, _sharpe  # noqa: E402

from data import fetch_ohlcv  # noqa: E402
from engine import compute_returns  # noqa: E402
from strategies import build_positions  # noqa: E402

PAIRS = [("RCOM.NS", "momentum"), ("RCOM.NS", "macd"), ("RELINFRA.NS", "macd"), ("RPOWER.NS", "macd")]
FUNNEL = Path(__file__).resolve().parents[2] / "planning" / "research" / "nifty-funnel.json"
OUT = FUNNEL.with_name("nifty-sides.json")
# How far a re-run Sharpe may sit from the published one before --check fails:
# this scores one continuous run, the study scored each stretch on its own.
TOLERANCE = 0.1


def equity(pos: pd.Series, returns: pd.Series, cost: float) -> pd.Series:
    turnover = pos.diff().abs()
    turnover.iloc[0] = abs(pos.iloc[0])
    return (1 + (pos * returns.fillna(0.0) - turnover * cost).fillna(0.0)).cumprod()


def stretch(pos, returns, close, window) -> dict:
    p = pos[window]
    long_only = pos.clip(lower=0)
    cost = COSTS["default"]
    return {
        "days": int(window.sum()),
        "long": int((p > 0).sum()),
        "short": int((p < 0).sum()),
        "flat": int((p == 0).sum()),
        "sharpe": round(_sharpe(equity(pos, returns, cost)[window]), 3),
        "long_only_sharpe": round(_sharpe(equity(long_only, returns, cost)[window]), 3),
        "hold_sharpe": round(_sharpe(close[window]), 3),
        "hold_return": round(float(close[window].iloc[-1] / close[window].iloc[0] - 1), 3),
    }


def main() -> int:
    saved = json.loads(FUNNEL.read_text())["universes"]["start_2011"]["default"]["rows"]
    rows, off = [], []
    for symbol, strategy in PAIRS:
        pub = next(r for r in saved if r["symbol"] == symbol and r["strategy"] == strategy)
        close = fetch_ohlcv(symbol, START, END)["Close"]
        returns = compute_returns(close)
        pos = build_positions(close, strategy, pub["best_params"])
        unseen = close.index >= pd.Timestamp(pub["split"])
        row = {
            "symbol": symbol, "strategy": strategy, "params": pub["best_params"],
            "published": {"tuning": pub["is_sharpe"], "unseen": pub["oos_sharpe"]},
            "tuning": stretch(pos, returns, close, ~unseen),
            "unseen": stretch(pos, returns, close, unseen),
        }
        rows.append(row)
        for part in ("tuning", "unseen"):
            if abs(row[part]["sharpe"] - row["published"][part]) > TOLERANCE:
                off.append(f"{symbol} {strategy} {part}: {row[part]['sharpe']} against {row['published'][part]}")
        print(symbol, strategy, "published", row["published"], "\n  tuning", row["tuning"], "\n  unseen", row["unseen"])
    for line in off:
        print("does not match the published Sharpe:", line)
    if "--check" not in sys.argv:
        OUT.write_text(json.dumps({"generated": time.strftime("%Y-%m-%d"), "cost": COSTS["default"], "rows": rows},
                                  indent=1) + "\n")
    return 1 if off else 0


if __name__ == "__main__":
    sys.exit(main())
