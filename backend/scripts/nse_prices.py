"""Download NSE's daily equity price files and corporate actions, politely.

    cd backend && .venv/bin/python scripts/nse_prices.py          # resumable; skips days already cached

Writes to backend/research_data/nse_cache/ (git-ignored; NSE's files are not
redistributed):
    bhav/YYYYMMDD.csv.gz   that day's EQ, BE and BZ lines: symbol, series, isin, close
    bhav/missing.txt       weekdays with no file (holidays), one per line
    ca/YYYY-MM.json        NSE's corporate-actions list for that month

One request at a time with a pause between them. Study 9's rules are in
planning/research/nse-plan.md.
"""

from __future__ import annotations

import gzip
import io
import json
import sys
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

CACHE = Path(__file__).resolve().parents[1] / "research_data" / "nse_cache"
FIRST, LAST = date(2014, 11, 3), date(2025, 12, 31)
NEW_FORMAT_FROM = date(2024, 7, 8)
SERIES = ("EQ", "BE", "BZ")
PAUSE = 0.6
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120 Safari/537.36"
)
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def bhav_url(d: date) -> str:
    if d >= NEW_FORMAT_FROM:
        return f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    mon = MONTHS[d.month - 1]
    return (
        f"https://nsearchives.nseindia.com/content/historical/EQUITIES/{d.year}/{mon}/"
        f"cm{d:%d}{mon}{d.year}bhav.csv.zip"
    )


def parse(raw: bytes, d: date) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        df = pd.read_csv(z.open(z.namelist()[0]))
    if d >= NEW_FORMAT_FROM:
        df = df.rename(columns={"TckrSymb": "symbol", "SctySrs": "series", "ISIN": "isin", "ClsPric": "close"})
    else:
        df = df.rename(columns={"SYMBOL": "symbol", "SERIES": "series", "ISIN": "isin", "CLOSE": "close"})
    df = df[df["series"].isin(SERIES)][["symbol", "series", "isin", "close"]]
    return df


def get(session: requests.Session, url: str) -> requests.Response | None:
    for attempt in range(4):
        try:
            r = session.get(url, timeout=30)
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code in (403, 404) and attempt >= 1:
            return r
        if r.status_code == 200:
            return r
        time.sleep(5 * (attempt + 1))
    return None


def download_bhav(session: requests.Session) -> None:
    out = CACHE / "bhav"
    out.mkdir(parents=True, exist_ok=True)
    missing_file = out / "missing.txt"
    missing = set(missing_file.read_text().split()) if missing_file.exists() else set()
    d, done = FIRST, 0
    while d <= LAST:
        key = f"{d:%Y%m%d}"
        target = out / f"{key}.csv.gz"
        if d.weekday() < 5 and not target.exists() and key not in missing:
            r = get(session, bhav_url(d))
            if r is not None and r.status_code == 200 and r.content[:2] == b"PK":
                df = parse(r.content, d)
                with gzip.open(target, "wt") as f:
                    df.to_csv(f, index=False)
            elif r is not None and r.status_code in (403, 404):
                missing.add(key)
                missing_file.write_text("\n".join(sorted(missing)) + "\n")
            else:
                print(f"  {key}: no answer, will retry on the next run", flush=True)
            done += 1
            if done % 100 == 0:
                print(f"  bhav {key} ({done} fetched this run)", flush=True)
            time.sleep(PAUSE)
        d += timedelta(days=1)


def download_actions(session: requests.Session) -> None:
    out = CACHE / "ca"
    out.mkdir(parents=True, exist_ok=True)
    y, m = FIRST.year, FIRST.month
    while (y, m) <= (LAST.year, LAST.month):
        target = out / f"{y}-{m:02d}.json"
        if not target.exists():
            start = date(y, m, 1)
            end = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
            url = (
                "https://www.nseindia.com/api/corporates-corporateActions?index=equities"
                f"&from_date={start:%d-%m-%Y}&to_date={end:%d-%m-%Y}"
            )
            r = get(session, url)
            if r is not None and r.status_code == 200:
                target.write_text(json.dumps(r.json()))
            else:
                print(f"  actions {y}-{m:02d}: no answer, will retry on the next run", flush=True)
            time.sleep(PAUSE * 2)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def main() -> int:
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-actions",
    })
    download_actions(s)
    print("corporate actions done", flush=True)
    download_bhav(s)
    days = len(list((CACHE / "bhav").glob("*.csv.gz")))
    print(f"daily files cached: {days}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
