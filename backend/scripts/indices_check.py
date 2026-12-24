"""Compare the Nifty 50, Next 50, Nifty 100, Midcap 150 and Smallcap 250 histories with archived official lists.

    cd backend && .venv/bin/python scripts/indices_check.py

Wayback Machine copies of NSE's official lists that the upstream project did
not validate against, matched by ISIN, as universe_check.py does for the Nifty
500. Exit 1 if any list differs by more than one swap (a file not yet refreshed
on a change's effective day). The official files are read into memory only,
never saved.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from index_universe import Index  # noqa: E402
from universe import isin_to_symbol, old_to_current  # noqa: E402
from universe_check import fetch  # noqa: E402

NSE = "https://archives.nseindia.com/content/indices/"
NI = "https://www.niftyindices.com/IndexConstituent/"
# Captures listed from the Wayback CDX API on 23 Dec 2026, not used by the upstream validation.
CAPTURES = (
    ("NIFTY50", "20230522051228", NSE + "ind_nifty50list.csv"),
    ("NIFTY50", "20250807042704", NSE + "ind_nifty50list.csv"),
    ("NIFTY50", "20260827161533", NI + "ind_nifty50list.csv"),
    ("NIFTY50", "20261015151352", NI + "ind_nifty50list.csv"),
    # Nifty Next 50 captures listed the same way on 23 Dec 2026 (for the Scan list).
    ("NIFTYNEXT50", "20230424220213", NSE + "ind_niftynext50list.csv"),
    ("NIFTYNEXT50", "20260827161548", NI + "ind_niftynext50list.csv"),
    ("NIFTYNEXT50", "20260930150752", NI + "ind_niftynext50list.csv"),
    # Nifty 100 captures listed the same way on 24 Dec 2026 (for the paper's indices table).
    ("NIFTY100", "20260827161608", NI + "ind_nifty100list.csv"),
    ("NIFTY100", "20260913153453", NI + "ind_nifty100list.csv"),
    ("NIFTY100", "20260930150812", NI + "ind_nifty100list.csv"),
    ("NIFTYMIDCAP150", "20260908164207", NI + "ind_niftymidcap150list.csv"),
    ("NIFTYMIDCAP150", "20261012151757", NI + "ind_niftymidcap150list.csv"),
    ("NIFTYSMALLCAP250", "20260904183253", NI + "ind_niftysmallcap250list.csv"),
    ("NIFTYSMALLCAP250", "20261025151114", NI + "ind_niftysmallcap250list.csv"),
)


def main() -> int:
    by_isin, by_old = isin_to_symbol(), old_to_current()
    worst = 0
    for name, ts, url in CAPTURES:
        off = fetch(ts, url)
        official = {by_isin.get(i) or by_old.get(s) or s for s, i in zip(off["Symbol"], off["ISIN Code"])}
        recon = Index(name).members(pd.Timestamp(ts[:8]))
        a, b = sorted(official - recon), sorted(recon - official)
        worst = max(worst, len(a), len(b))
        print(f"{name} {ts[:8]}: official {len(official)}, reconstructed {len(recon)}, "
              f"only official {a}, only reconstructed {b}")
    return 0 if worst <= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
