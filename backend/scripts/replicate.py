"""Reproduce the working paper from empty caches: download, re-run every study, compare.

    cd backend && .venv/bin/python scripts/replicate.py             # the whole run
    cd backend && .venv/bin/python scripts/replicate.py --manifest  # (maintainer) record input checksums

What it does, in order:
  1. Downloads NSE's daily files, corporate actions and equity list
     (nse_prices.py; resumable, skips anything already cached).
  2. Re-runs every study whose results feed the paper, in dependency order.
     Each writes its results file as usual; Yahoo, Tiingo and the factor
     libraries are downloaded by the studies themselves.
  3. Rewrites planning/research/paper/numbers.tex (paper_numbers.py).
  4. Compares every input with the committed checksums
     (planning/research/replication/inputs.sha256) and every number in the
     rewritten numbers.tex with the committed one, and prints what differs.

Exit 0 if every India figure (all built from NSE's own files) is the same as
committed, 1 otherwise. US figures depend on Yahoo and Tiingo, which change
what they serve over time; they are listed, not required to match. Run it in
a fresh clone: it rewrites the results files, so `git diff` afterwards shows
exactly what changed. Nothing downloaded is redistributed; the caches are
git-ignored. US figures need a free Tiingo key in ~/.config/finertia/tiingo_key
(without it the US runs on Yahoo alone and its figures will differ).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
DATA = BACKEND / "research_data"
NUMBERS = ROOT / "planning" / "research" / "paper" / "numbers.tex"
MANIFEST = ROOT / "planning" / "research" / "replication" / "inputs.sha256"
TIINGO_KEY = Path.home() / ".config" / "finertia" / "tiingo_key"

STEPS = (
    ("NSE downloads", "nse_prices.py"),
    ("Study 8: Nifty 500 on Yahoo prices", "nifty500_study.py"),
    ("Study 9: NSE prices", "nse_study.py"),
    ("Paper: decomposition and robustness", "paper_study.py"),
    ("Strategies, India and US", "strategies_study.py"),
    ("Factor attribution", "factors_study.py"),
    ("Other indices", "indices_study.py"),
    ("Traded-value weights", "tvweight_study.py"),
    ("Rule-based top 500", "rulebased_study.py"),
    ("Who joins", "jointype_study.py"),
    ("Paper numbers", "paper_numbers.py"),
)


# ---------------------------------------------------------------- inputs


def _digest(p: Path) -> str:
    if p.suffix == ".gz":
        data = gzip.decompress(p.read_bytes())  # the gzip header holds a write time; hash the content
    elif p.parent.name == "ca" and p.suffix == ".json":
        rows = json.loads(p.read_text())  # NSE's API may return the same rows in another order
        data = "\n".join(sorted(json.dumps(r, sort_keys=True) for r in rows)).encode()
    else:
        data = p.read_bytes()
    return hashlib.sha256(data).hexdigest()


def inputs() -> dict[str, str]:
    files = [*sorted((DATA / "nse_cache").rglob("*.csv.gz")), *sorted((DATA / "nse_cache" / "ca").glob("*.json")),
             DATA / "nse_cache" / "listing" / "EQUITY_L.csv", *sorted((DATA / "factor_cache").glob("*"))]
    return {str(p.relative_to(DATA)): _digest(p) for p in files if p.exists()}


def read_manifest() -> dict[str, str]:
    out = {}
    for line in MANIFEST.read_text().splitlines():
        if line and not line.startswith("#"):
            h, name = line.split(maxsplit=1)
            out[name] = h
    return out


def compare_inputs() -> list[str]:
    want, got = read_manifest(), inputs()
    same = sum(1 for k in want if got.get(k) == want[k])
    missing = [k for k in want if k not in got]
    changed = [k for k in want if k in got and got[k] != want[k]]
    extra = [k for k in got if k not in want]
    lines = [f"inputs: {same} of {len(want)} identical to the committed checksums"]
    if changed:
        lines.append(f"  changed ({len(changed)}): " + ", ".join(changed[:12]) + (" ..." if len(changed) > 12 else ""))
    if missing:
        lines.append(f"  not downloaded ({len(missing)}): " + ", ".join(missing[:12]) + (" ..." if len(missing) > 12 else ""))
    if extra:
        lines.append(f"  not in the manifest ({len(extra)}): " + ", ".join(extra[:12]))
    return lines


# ---------------------------------------------------------------- numbers


def macros(text: str) -> dict[str, str]:
    return dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*?)\}\n(?=\\newcommand|\Z)", text + "\n", flags=re.S))


def committed_numbers() -> str:
    rel = NUMBERS.relative_to(ROOT)
    return subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


# ---------------------------------------------------------------- run


def main() -> int:
    if "--manifest" in sys.argv:
        got = inputs()
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text("# sha256 of every downloaded input, relative to backend/research_data/.\n"
                            "# .csv.gz: of the decompressed content; ca/*.json: of the rows sorted.\n"
                            + "".join(f"{h}  {k}\n" for k, h in sorted(got.items())))
        print(f"wrote {len(got)} checksums to {MANIFEST}")
        return 0

    before = committed_numbers()
    if not TIINGO_KEY.exists():
        print("note: no Tiingo key; the US runs on Yahoo alone and its figures will differ", flush=True)
    env = {**os.environ, "PYTHONPATH": str(BACKEND)}
    t_all = time.time()
    timings = []
    for name, script in STEPS:
        t0 = time.time()
        print(f"\n=== {name} ({script})", flush=True)
        r = subprocess.run([sys.executable, str(BACKEND / "scripts" / script)], cwd=BACKEND, env=env)
        timings.append((name, time.time() - t0))
        if r.returncode != 0:
            print(f"FAILED: {script} exited {r.returncode}")
            return 1

    print("\n=== Summary")
    for name, secs in timings:
        print(f"  {name:40s} {secs / 60:6.1f} min")
    print(f"  {'total':40s} {(time.time() - t_all) / 60:6.1f} min")
    size = sum(p.stat().st_size for p in DATA.rglob("*") if p.is_file())
    print(f"  research data on disk: {size / 1e6:.0f} MB")
    for line in compare_inputs():
        print(line)

    old, new = units(macros(before)), units(macros(NUMBERS.read_text()))
    diff = [k for k in old if new.get(k) != old[k]]
    us = [k for k in diff if is_us(k, old[k])]
    india = [k for k in diff if k not in us]
    n_us = sum(1 for k in old if is_us(k, old[k]))
    print(f"paper numbers: {len(old) - len(diff)} of {len(old)} identical to the committed numbers.tex")
    print(f"  India (NSE's files): {len(old) - n_us - len(india)} of {len(old) - n_us} identical")
    print(f"  US (Yahoo and Tiingo): {n_us - len(us)} of {n_us} identical")
    for k in india + us:
        print(f"  {'US   ' if k in us else 'INDIA'} {k}: {old[k][:70]} -> {str(new.get(k))[:70]}")
    return 0 if not india else 1


def units(m: dict[str, str]) -> dict[str, str]:
    """One entry per number: table macros are split into their rows."""
    out = {}
    for k, v in m.items():
        rows = [r.strip() for r in v.split("\n") if r.strip() and r.strip() != "%"]
        if len(rows) > 1 or v.startswith("%"):
            for i, r in enumerate(rows):
                out[f"\\{k}[{i}]"] = r
        else:
            out[f"\\{k}"] = v
    return out


def is_us(key: str, value: str) -> bool:
    name = key.split("[")[0].lstrip("\\")
    return value.startswith("US ") or name.endswith(("Us", "UsFive")) or name.startswith("us")

if __name__ == "__main__":
    sys.exit(main())
