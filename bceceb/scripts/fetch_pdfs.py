#!/usr/bin/env python3
"""
Download every BCECEB PDF in sources.PDFS (to raw/pdf/) and sources.DOCS
(prospectuses and seat matrices, to raw/docs/). Polite: one request a
second, skips files already present (--force re-downloads). Refuses
anything that isn't a PDF (the site answers a missing file with an HTML
page and HTTP 404).

If a file has gone from the site, take it from GCS instead:
  gsutil cp gs://avantifellows-external-data/bceceb/raw/pdf/<name> raw/pdf/

Usage:
  python3 scripts/fetch_pdfs.py [--force]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import BASE_URL, DOCS, PDFS, RAW_DOCS, RAW_PDF

UA = {"User-Agent": "Mozilla/5.0 (compatible; data-pipeline)"}


def get(url: str, dest: Path, force: bool) -> None:
    if dest.exists() and not force:
        print(f"  have {dest.name}")
        return
    r = requests.get(url, headers=UA, timeout=300)
    if r.status_code != 200 or not r.content.startswith(b"%PDF"):
        raise SystemExit(f"{url}: HTTP {r.status_code}, not a PDF")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    print(f"  got  {dest.name} ({len(r.content)/1e6:.1f} MB)")
    time.sleep(1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    for p in PDFS:
        get(p.url, p.path, args.force)
    for d in DOCS:
        get(f"{BASE_URL}/{d}", RAW_DOCS / Path(d).name, args.force)
    print("✓ done.")


if __name__ == "__main__":
    main()
