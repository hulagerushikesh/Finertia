"""Compare the Nifty 500 membership history with archived official lists.

    cd backend && .venv/bin/python scripts/universe_check.py

Downloads six Wayback Machine copies of NSE's official Nifty 500 list that the
upstream project did not validate against, matches companies by ISIN, and
prints the differences. Exit 1 if any list differs by more than one swap (a
file not yet refreshed on a change's effective day). The official files are
read into memory only, never saved.
"""

from __future__ import annotations

import gzip
import io
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from universe import isin_to_symbol, members, old_to_current  # noqa: E402

CAPTURES = (
    ("20220504103923", "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"),
    ("20230404164710", "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"),
    ("20240226224931", "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"),
    ("20260827161651", "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"),
    ("20261009150703", "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"),
    ("20261022150913", "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"),
)


def fetch(ts: str, url: str) -> pd.DataFrame:
    req = urllib.request.Request(f"https://web.archive.org/web/{ts}id_/{url}", headers={"User-Agent": "research-script"})
    raw = urllib.request.urlopen(req, timeout=60).read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return pd.read_csv(io.BytesIO(raw))


def main() -> int:
    by_isin, by_old = isin_to_symbol(), old_to_current()
    worst = 0
    for ts, url in CAPTURES:
        off = fetch(ts, url)
        official = {by_isin.get(i) or by_old.get(s) or s for s, i in zip(off["Symbol"], off["ISIN Code"])}
        recon = members(pd.Timestamp(ts[:8]))
        a, b = sorted(official - recon), sorted(recon - official)
        worst = max(worst, len(a), len(b))
        print(f"{ts[:8]}: official {len(official)}, reconstructed {len(recon)}, only official {a}, only reconstructed {b}")
    return 0 if worst <= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
