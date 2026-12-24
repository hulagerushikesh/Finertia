"""Download NSE's daily equity price files and corporate actions, politely.

    cd backend && .venv/bin/python scripts/nse_prices.py   # resumable; skips days and months already cached

One pass fetches each daily file once and keeps both the closing price and the
traded value. (`--traded-value` is still accepted and does the same.)

Writes to backend/research_data/nse_cache/ (git-ignored; NSE's files are not
redistributed):
    bhav/YYYYMMDD.csv.gz   that day's EQ, BE and BZ lines: symbol, series, isin, close
    bhav/missing.txt       weekdays with no file (holidays), one per line
    tv/YYYYMMDD.csv.gz     that day's EQ, BE and BZ lines: symbol, series, isin, value (rupees traded)
    ca/YYYY-MM.json        NSE's corporate-actions list for that month
    listing/EQUITY_L.csv   NSE's current equity list with listing dates (the join-type study)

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


def parse(raw: bytes, d: date, field: str = "close") -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        df = pd.read_csv(z.open(z.namelist()[0]))
    if d >= NEW_FORMAT_FROM:
        df = df.rename(columns={"TckrSymb": "symbol", "SctySrs": "series", "ISIN": "isin", "ClsPric": "close",
                                "TtlTrfVal": "value"})
    else:
        df = df.rename(columns={"SYMBOL": "symbol", "SERIES": "series", "ISIN": "isin", "CLOSE": "close",
                                "TOTTRDVAL": "value"})
    df = df[df["series"].isin(SERIES)][["symbol", "series", "isin", field]]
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
    """Each weekday's file once, written as bhav/ (close) and tv/ (traded value)."""
    outs = {"close": CACHE / "bhav", "value": CACHE / "tv"}
    for o in outs.values():
        o.mkdir(parents=True, exist_ok=True)
    missing_file = outs["close"] / "missing.txt"
    missing = set(missing_file.read_text().split()) if missing_file.exists() else set()
    d, done = FIRST, 0
    while d <= LAST:
        key = f"{d:%Y%m%d}"
        need = {f: o / f"{key}.csv.gz" for f, o in outs.items() if not (o / f"{key}.csv.gz").exists()}
        if d.weekday() < 5 and need and key not in missing:
            r = get(session, bhav_url(d))
            if r is not None and r.status_code == 200 and r.content[:2] == b"PK":
                for field, target in need.items():
                    with gzip.open(target, "wt") as f:
                        parse(r.content, d, field).to_csv(f, index=False)
            elif r is not None and r.status_code in (403, 404):
                missing.add(key)
                missing_file.write_text("\n".join(sorted(missing)) + "\n")
            else:
                print(f"  {key}: no answer, will retry on the next run", flush=True)
            done += 1
            if done % 100 == 0:
                print(f"  daily files {key} ({done} fetched this run)", flush=True)
            time.sleep(PAUSE)
        d += timedelta(days=1)


def download_listing(session: requests.Session) -> None:
    out = CACHE / "listing" / "EQUITY_L.csv"
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    r = get(session, "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv")
    if r is None or r.status_code != 200:
        raise SystemExit("NSE's equity list did not download; run again later")
    out.write_bytes(r.content)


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
    download_listing(s)
    download_bhav(s)
    print(f"daily files cached: {len(list((CACHE / 'bhav').glob('*.csv.gz')))} prices, "
          f"{len(list((CACHE / 'tv').glob('*.csv.gz')))} traded value", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
