#!/usr/bin/env python3
"""
Download each GGSIPU B.Tech cut-off report in sources.REPORTS to
raw/<raw_name>.pdf (verbatim). The CDN serves the files directly; no session.

Usage:
  python3 scripts/fetch_reports.py            # fetch missing
  python3 scripts/fetch_reports.py --force
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import RAW, REPORTS

UA = "Mozilla/5.0 (compatible; AvantiFellows-open-data; +https://avantifellows.org)"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    for rep in REPORTS:
        out = RAW / rep.raw_name
        if out.exists() and not args.force:
            continue
        req = urllib.request.Request(rep.url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
        if not data.startswith(b"%PDF"):
            raise SystemExit(f"{rep.url}: not a PDF")
        out.write_bytes(data)
        print(f"  {rep.raw_name}: {len(data)/1e3:.0f} kB", flush=True)
        time.sleep(1)
    print("✓ done.")


if __name__ == "__main__":
    main()
